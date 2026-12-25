"""Work on the files of one table of the lake, as a short job on the Python cluster.

Iceberg offers this work for a job that never ends (`TableMaintenance`), which would keep a slot for ever. So this takes
its parts, and gives them one order. The method that takes the order is not public in Iceberg.
"""

import time
from typing import Any

import flink
from pyflink.java_gateway import get_gateway
from pyflink.util.java_utils import to_jarray

_MB = 1024**2
_API = "org.apache.iceberg.flink.maintenance.api"


def maintain(asked: dict) -> dict:
    java = get_gateway().jvm
    settings = {
        "pipeline.name": asked["job_name"],
        "execution.runtime-mode": "streaming",
        "restart-strategy.type": "none",  # the platform tries again later
    }
    stream = flink.environment(settings, start=True)._j_tenv.execEnv()
    table = _table(java, asked["catalog"], asked["table"])
    table.open()
    _append(java, _work(java, asked), _one_order(java, stream), table, asked)
    return {"job_id": str(stream.executeAsync(asked["job_name"]).getJobID())}


def _table(java: Any, options: dict[str, str], name: str) -> Any:
    properties = java.java.util.HashMap()
    for key, value in options.items():
        properties.put(key, value)
    iceberg, settings = java.org.apache.iceberg, java.org.apache.hadoop.conf.Configuration()
    catalog = iceberg.flink.CatalogLoader.rest(options["warehouse"], settings, properties)
    return iceberg.flink.TableLoader.fromCatalog(catalog, iceberg.catalog.TableIdentifier.parse(name))


def _work(java: Any, asked: dict) -> Any:
    api, seconds = java.org.apache.iceberg.flink.maintenance.api, java.java.time.Duration.ofSeconds
    if asked["work"] == "expire":
        return api.ExpireSnapshots.builder().maxSnapshotAge(seconds(asked["keep_seconds"])).retainLast(1)
    if asked["work"] == "clean":
        return api.DeleteOrphanFiles.builder().minAge(seconds(asked["unused_seconds"]))
    # Files of 128 MB. At most 10 GB at once, so that it ends soon; the rest is for the next time.
    merge = api.RewriteDataFiles.builder().targetFileSizeBytes(128 * _MB).minInputFiles(2)
    merge = merge.maxFileGroupSizeBytes(1024 * _MB).maxRewriteBytes(10 * 1024 * _MB)
    return merge.deleteFileThreshold(1) if asked["without_deleted_rows"] else merge


def _one_order(java: Any, stream: Any) -> Any:
    """A stream of one order. Its time counts: files and versions are old or new compared with it."""
    api = java.org.apache.iceberg.flink.maintenance.api
    order = api.Trigger.create(int(time.time() * 1000), 0)
    orders = stream.fromCollection(java.java.util.Collections.singletonList(order))
    orders = orders.assignTimestampsAndWatermarks(api.TableMaintenance.PunctuatedWatermarkStrategy())
    return orders.disableChaining()  # what runs together with a source is logged without the id of the job


def _append(java: Any, work: Any, orders: Any, table: Any, asked: dict) -> None:
    loader = java.java.lang.Thread.currentThread().getContextClassLoader()
    builder = java.java.lang.Class.forName(f"{_API}.MaintenanceTaskBuilder", True, loader)
    [append] = [
        one for one in builder.getDeclaredMethods() if one.getName() == "append" and one.getParameterCount() == 8
    ]
    append.setAccessible(True)
    # After the names for the log: the number of the work, the table, a part of ids, a slot group, and parallelism.
    append.invoke(work, to_jarray(java.Object, [orders, asked["table"], asked["work"], 0, table, "lake", None, 1]))
