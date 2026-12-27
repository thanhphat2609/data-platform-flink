# 7. What we learned

## Mistakes that taught us something

**Deleting too much.** Our first cleanup of old table versions had a wrong clock. Its idea of "now" was the end of all time. So *every* version was old enough to delete. It was a test table, and now a test checks that young versions stay. A program that deletes should first have to prove what it will *not* delete.

**"Finished" is not "worked".** Some of Flink's cleanup jobs end with the word FINISHED even when the work inside failed. The truth was only in a log on the worker. Check the result, not the status.

**Comparing at the same time is not fair.** To compare two versions, we first stopped both at the same *time*. Even two equal versions gave different results, because a message can arrive later than its time says. Now both stop at the same *message*.

**Tests must clean up.** One of our tests failed because others had left jobs running, and no slots were free. It is the same rule as for people: a slot is taken until somebody gives it back.

## From one computer to real machines

For eight of nine milestones, one computer played the master and all the workers, with the same files that real machines use. Then came three small machines in Azure, with 2 processors and 8 GB each.

What worked at once is not very interesting. This is what was different:

- **Containers on different machines do not see each other.** On one computer they share a network that Docker makes. On real machines, each container uses the network of its machine.
- **Flink also uses random ports**, for the rows of a live query and for its numbers. So between the machines everything must be open, and to the internet nothing. Flink has no sign-in: whoever reaches it can run code there.
- **Storage wants two kinds of keys.** Flink uses the key of the storage account. The catalog cannot, and writes its files with the identity of the master.
- **Money is a setting, too.** Machines that nobody uses are stopped. After a start, everything came back by itself.

And the whole demo ran there, with all its steps. A worker was lost, and its jobs went on on the other one.

## What the numbers say

We measured these on one computer, with a stand-in for cloud storage:

| Work on a table | Before | After |
|---|---|---|
| Merge small files | 52 files | 1 file, in 3 seconds |
| Merge a table with a key | 49,730 stored rows | 29 stored rows |
| Remove old versions | 34 versions | 2 versions |

In the second line, readers saw the same 4 rows all the time. The rest were old values of the same rows.

## What is not proven yet

An honest book has this page.

- **More data.** The machines in Azure have seen one demo's worth of data, not many gigabytes.
- **A third worker.** On one computer it joins by itself. On real machines nobody has tried it yet.
- **One-click deployment.** The script that puts a new version on all machines works. The button in GitHub that calls it has not been pressed yet.
- **SQL Server.** The connection exists, and was tested only without a real server.
- **Many users.** Nobody has tried it with a hundred people at once.
- **The master.** There is one. If it is lost, jobs wait until it is back. Only the backup was tested.
- **Python is powerful.** A function can read what its container can read. It is for people you trust.

## What comes next

A third worker, more data, and the first deployment from GitHub. After that come the things that a real company needs and a demo does not: https for the web page, backups in another place than the master's disk, and Kafka with a password.

## The whole book on one page

1. A stream is a question that is never finished. The memory of the answer is called state.
2. Save the state outside the machine that uses it.
3. To change something that runs: save, stop, start, check, and go back if needed.
4. Test with real data, and write the results somewhere else.
5. A table in a lake is a list of files. A change is a new list.
6. Somebody must look after the tables. Let it be a program, and let it do as little as possible.
7. Make the right way the easy way. That is what a platform is.
