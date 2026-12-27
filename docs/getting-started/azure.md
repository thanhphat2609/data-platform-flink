# Run it on Azure

One master and two workers, as real machines. You set it up once; after that a new version is one click in GitHub.

## 1. Make the machines

Three virtual machines with **Ubuntu 24.04** and Intel or AMD processors, 2 processors and 8 GB each (such as `Standard_B2as_v2`), in the same virtual network. The disk needs at least 64 GB. One of them is the master.

| Machine | Inbound rules |
|---|---|
| Master | Port 22, from your own IP address only |
| Workers | None |

Keep Azure's own rule `AllowVnetInBound`: the machines talk on many ports, some of them random. **Never open another port to the internet.** Flink has no sign-in, so whoever reaches it can run code there.

Give each machine a fixed private address. The workers also need a way out to the internet, to load Docker images.

## 2. Make the storage

1. A storage account with two containers: `flink-state` and `flink-lake`. It works without a hierarchical namespace.
2. On the master: **Identity → System assigned → On**.
3. On the storage account: **Access Control (IAM) → Add role assignment → Storage Blob Data Contributor**, for the managed identity of the master.

Why both a key and an identity? Flink uses the key, for the saved states and the rows. The catalog of the lake cannot use a key; it writes its lists of files as the identity of the master.

## 3. Prepare the machines

On all three, install Docker from [its own packages](https://docs.docker.com/engine/install/ubuntu/), and let your user use it:

```bash
sudo usermod -aG docker "$USER"
```

The master reaches the workers over SSH. On the master, make a key without a passphrase, and add the public part to `~/.ssh/authorized_keys` on each worker:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
```

Connect once from the master to each worker, to accept its name: `ssh 172.16.0.4`.

Give the master 4 GB of swap. Its programs fit into 8 GB, but without much to spare.

## 4. Fill in GitHub

**Settings → Secrets and variables → Actions.**

| Variable | Example |
|---|---|
| `PROD_DEPLOY_ENABLED` | `true`. With `false`, the deploy workflow does nothing |
| `MASTER_HOST` | `172.16.0.6`, the private address of the master |
| `WORKER_HOSTS` | `172.16.0.4 172.16.0.5`, with a space between them. The first one also runs the sample Kafka and MySQL |
| `STORAGE_ACCOUNT` | The name of the storage account |
| `ADMIN_EMAIL` | Who signs in first |

| Secret | |
|---|---|
| `STORAGE_KEY` | A key of the storage account |
| `DATABASE_PASSWORD` | Any long text of letters and numbers |
| `SECRET_KEY` | At least 32 characters. **Keep a copy**: without it the passwords of connections are lost |
| `LAKE_SECRET` | At least 32 characters |
| `ADMIN_PASSWORD` | For the first sign-in |

`DATABASE_PASSWORD`, `LAKE_SECRET` and `ADMIN_PASSWORD` count only the first time. A new value later does not change what is already in the database, and the platform then cannot sign in.

## 5. Let GitHub reach the master

The workflow runs on the master itself, so no port is open for GitHub. In the repository: **Settings → Actions → Runners → New self-hosted runner → Linux**. Follow the steps on the master, give it the label `flink-master`, and install it as a service:

```bash
sudo ./svc.sh install && sudo ./svc.sh start
```

Only for a private repository: whoever can change a workflow can run commands on the master.

## 6. Deploy

**Actions → deploy → Run workflow.** The first time takes about 10 minutes. It builds the images on the master, sends the Flink image to the workers, and starts everything. Later, only what changed is restarted. A changed Flink image restarts the clusters; jobs then go on from their last saved state.

## 7. Open it

The web app has no address on the internet. Open a tunnel from your computer, and keep it open:

```bash
ssh -i <your key> -L 8080:localhost:8080 azureuser@<public address of the master>
```

Then go to http://localhost:8080. [The demo](../guides/demo.md) shows what to do there.

## Add a worker

Prepare a new machine as in step 3, add its address to `WORKER_HOSTS`, and run the workflow again.

## Save money

Stop (deallocate) the machines when you do not use them. After a start, everything comes back by itself, and jobs go on from their saved state.

**Before you delete the machines, set `PROD_DEPLOY_ENABLED` to `false`.** Otherwise a deployment waits for a master that is gone.

## If something is wrong

| You see | Do |
|---|---|
| `Failed to write json to file: abfss://…` | The master's identity has no role on the storage account yet. A new role takes some minutes |
| The workflow waits and does not start | The runner on the master is not running, or has no label `flink-master` |
| SSH does not answer | Your own IP address has changed. Update the rule for port 22 |

## Not ready for more than a demo

- The sample Kafka and MySQL have passwords that are in this repository. Only the private network protects them.
- There is no https. For more people, put a web server with a certificate in front, and set `COOKIE_SECURE=true` and `PUBLIC_URL`.
- Backups stay on the disk of the master.
- Kafka with a password, such as Azure Event Hubs, does not work yet.
