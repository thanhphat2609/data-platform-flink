"""Copies of Kafka topics and database tables into the lake. The platform writes the job, and watches the source."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.ingestion import Ingestion
from ..db.models import Connection, Job, StreamTable, User
from ..ingestion.changes import COPIED_AT, Change, accept, compare, query, result, types_of
from ..jobs import store
from ..lake import tables as lake_tables
from ..operations.audit import record
from ..tables.check import check_table
from .deps import Db, Editor, Me, Platform, must_be_theirs
from .jobs import JobLine, VersionInput, job_line, must_work, save_version
from .tables import TableInput

router = APIRouter(prefix="/ingestions", tags=["ingestions"])


class NewIngestion(TableInput):
    """The source, as a table. `name` and `key_columns` are of the new table in the lake."""

    name: str = Field(max_length=56)  # the source gets the same name, and a word more

    @model_validator(mode="after")
    def _source(self) -> "NewIngestion":
        if self.lake:
            raise ValueError("Choose a Kafka topic or a table of a database")
        if COPIED_AT in {column.name for column in self.columns}:
            raise ValueError(f"The platform adds a column {COPIED_AT} itself. Leave this one out")
        return self


class ChangeOut(BaseModel):
    text: str
    breaks: bool
    type: str | None  # in the lake, once it is accepted. None: the column is left out


class IngestionOut(BaseModel):
    job: JobLine
    source: str  # the topic, or the table in the database
    connection: str | None  # its name. None: Kafka
    table: str
    changes: list[ChangeOut]


@router.get("")
def list_ingestions(_: Me, db: Db) -> list[IngestionOut]:
    versions, deployments = store.newest_of_each_job(db)
    found = db.execute(select(Ingestion, Job).join(Job, Job.id == Ingestion.job_id).order_by(Job.name))
    return [_out(db, copy, job_line(job, versions[job.id], deployments.get(job.id))) for copy, job in found]


@router.post("", status_code=201)
async def create(body: NewIngestion, me: Editor, db: Db, platform: Platform) -> IngestionOut:
    """Two tables and a job. The job is not deployed yet."""
    source, lake = _tables(body, me, db)
    name = f"Copy {lake.name}"
    taken = set(db.scalars(select(StreamTable.name).where(StreamTable.name.in_((source.name, lake.name)))))
    if taken or db.scalar(select(Job).where(Job.name == name)):
        raise HTTPException(409, f"There is already a {f'table {min(taken)}' if taken else f'job {name}'}")
    wanted = types_of(source.columns)
    known = await platform.sources.look(source, wanted)
    if wrong := [change for change in compare(wanted, known, wanted) if change.breaks]:
        raise HTTPException(422, f"The columns do not fit the source: {wrong[0]}")
    await check_table(platform.live, platform.ddl, source, "stream")
    await lake_tables.make(platform.catalog, platform.live, platform.ddl, lake)
    try:
        db.add_all([source, lake])
        db.flush()
        version = VersionInput(sql=query(source.name, source.columns, lake.columns), output=lake.name)
        checked = await must_work(version, me, db, platform)
        job = Job(name=name, description=body.description, team=me.team, created_by=me.email)
        db.add(job)
        db.flush()
        copy = Ingestion(job_id=job.id, source_id=source.id, table_id=lake.id, known=known, changes=[])
        db.add(copy)
        record(db, me, "added", f"ingestion {lake.name}", f"from {body.topic or body.database_table}")
        save_version(db, job, version, checked, me, platform)
    except Exception:
        await platform.catalog.drop(lake.name)
        raise
    return _one(db, copy)


@router.post("/{job_id}/accept")
async def accept_changes(job_id: str, me: Editor, db: Db, platform: Platform) -> IngestionOut:
    """Make a new version of the copy that fits the source as it is now."""
    copy = db.get(Ingestion, job_id)
    if copy is None:
        raise HTTPException(404, "This ingestion does not exist")
    job = db.get_one(Job, job_id)
    must_be_theirs(me, job)
    source, lake = db.get_one(StreamTable, copy.source_id), db.get_one(StreamTable, copy.table_id)
    newest = store.versions(db, job_id)[0]
    if newest.sql != query(source.name, source.columns, lake.columns):
        raise HTTPException(409, "Somebody has changed the SQL of this copy. Change it once more under Streaming jobs")
    now = await platform.sources.look(source, copy.known)
    changes = compare(copy.known, now, types_of(source.columns))
    if changes:
        accepted = accept(changes, source.columns, lake.columns, lake.key_columns)
        await platform.catalog.change(lake.name, accepted.lake)
        source.columns, lake.columns = accepted.source, accepted.lake
        db.flush()
        version = VersionInput(
            sql=query(source.name, source.columns, lake.columns),
            output=lake.name,
            parallelism=newest.parallelism,
            note=f"The source has changed: {', '.join(map(str, changes))}"[:500],
        )
        if version.sql != newest.sql:
            save_version(db, job, version, await must_work(version, me, db, platform), me, platform)
    copy.known, copy.changes = now, []
    db.commit()
    return _one(db, copy)


def _tables(body: NewIngestion, me: User, db: Session) -> tuple[StreamTable, StreamTable]:
    """The source, and the table in the lake. A copy has a source table of its own, so it changes nothing for others."""
    mine = {"team": me.team, "created_by": me.email}
    where = body.model_dump(include={"topic", "connection_id", "database_table"})
    columns = [column.model_dump() for column in body.columns]
    source = StreamTable(
        name=f"{body.name}_source",
        description=f"What {body.name} is copied from",
        **mine,
        **where,
        columns=columns,
        key_columns=[] if body.topic else body.key_columns,
    )
    if body.connection_id:
        source.connection = db.get(Connection, body.connection_id)
        _must_be_followed(source.connection, body)
    copied_at = {"name": COPIED_AT, "type": "TIMESTAMP_LTZ(6)"}
    lake = StreamTable(
        name=body.name,
        description=body.description,
        **mine,
        lake=True,
        columns=[*columns, copied_at],
        key_columns=body.key_columns,
    )
    return source, lake


def _must_be_followed(connection: Connection | None, body: NewIngestion) -> None:
    if connection is None:
        raise HTTPException(422, "This connection does not exist")
    if not connection.follow:
        raise HTTPException(422, f"The connection {connection.name} does not follow changes. An admin can turn it on")
    if not body.key_columns:
        raise HTTPException(422, f"{body.database_table} has no primary key, so its changes cannot be followed")


def _one(db: Session, copy: Ingestion) -> IngestionOut:
    versions, deployments = store.versions(db, copy.job_id), store.deployments(db, copy.job_id, 1)
    return _out(db, copy, job_line(db.get_one(Job, copy.job_id), versions[0], next(iter(deployments), None)))


def _out(db: Session, copy: Ingestion, job: JobLine) -> IngestionOut:
    source, lake = db.get_one(StreamTable, copy.source_id), db.get_one(StreamTable, copy.table_id)
    changes = [Change(**change) for change in copy.changes]
    stored = types_of(lake.columns)
    return IngestionOut(
        job=job,
        source=source.topic or source.database_table or "",
        connection=source.connection.name if source.connection else None,
        table=lake.name,
        changes=[ChangeOut(text=str(one), breaks=one.breaks, type=result(one, stored)) for one in changes],
    )
