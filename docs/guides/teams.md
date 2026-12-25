# People, teams and reviews

## Roles

| | Viewer | Editor | Admin |
|---|---|---|---|
| Look at everything; live queries, own worksheets | yes | yes | yes |
| Make tables and jobs; change those of the own team | | yes | yes |
| Change the things of every team | | | yes |
| Connections, people, reviews, alert channels, audit log | | | yes |

A **team** is a name, such as *Food*. What you make belongs to your team, also when you leave. A job can only write into a table of your team; it can read every table.

**Add a person** (admins): *Set up → People*. Choose a password and tell it to the person, who changes it with **Change password** in the menu. The platform sends no mail. Somebody forgot the password? Open the person, and write a new one. This also signs the person out everywhere.

After 10 wrong passwords, an email must wait 15 minutes.

## Reviews

When an editor saves a job, the version **waits for a review**. It cannot run yet, and a version that was approved before goes on running.

1. An admin opens *Operate → Reviews* and sees what is different from the version that was approved last, and what its last [test](streaming-jobs.md#test-it-first) has shown.
2. **Approve**, or write a comment and **Send back**. The comment is shown on the page of the job.
3. A streaming job is now deployed by its team. A batch job uses the new version from its next run.

What an admin saves is approved at once. A decision stays: to change it, save a new version. The schedule and the retries of a batch job are not part of a version, so they change without a review.

![The list of reviews, with what is different in the SQL](../images/reviews-light.png)

No reviews wanted? Set `DPF_REVIEWS=false`: then every version is approved when it is saved.

## Audit log

*Operate → Audit log* says who added, changed, deployed, approved or deleted what, and when. It is written together with the change. The platform has no button to change or delete it; who can reach the database can.
