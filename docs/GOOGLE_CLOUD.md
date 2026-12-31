# A small private test on Google Cloud

`infrastructure/gcp/readsphere.sh` puts the library on Google Cloud for a handful of people. Nobody can reach it, not even the sign-in page, unless you invite their Google account. It is meant for a test, not a public launch: see [Deployment and EPUB imports](DEPLOYMENT.md) for what that needs.

## Before you start

You need a Google Cloud project that you own, with billing turned on. A new project just for this is easiest to delete later.

**It costs money.** At Google's list prices for `us-central1`, the database costs about US$10 a month for as long as it runs: $0.0105 an hour for the smallest size, plus about $1.70 a month for 10 GB of storage ([Cloud SQL pricing](https://cloud.google.com/sql/pricing)). The web service, the book files and the builds are charged by use on top of that, and are small for a few readers. Set a [budget alert](https://console.cloud.google.com/billing/budgets) if you want to be told when it goes over an amount.

## Set it up

1. Open [Google Cloud Shell](https://shell.cloud.google.com), which already has the tools and your sign-in.
2. Get the code and choose your project:

   ```bash
   git clone --branch BRANCH https://github.com/rajarathinam274-stack/ReadSphere-AI.git
   cd ReadSphere-AI
   gcloud config set project YOUR_PROJECT_ID
   ```

   Leave out `--branch BRANCH` once these files are on the default branch.
3. Run `bash infrastructure/gcp/readsphere.sh setup`. It says what it will create and waits for you to type `yes`. The first run takes about 15 minutes, mostly for the database. If it stops part of the way, run it again: it carries on from what is there.
4. Run `bash infrastructure/gcp/readsphere.sh open`, then choose **Web Preview** and **Preview on port 8080** at the top of Cloud Shell.
5. Create an account in the library. In a second Cloud Shell tab, run `bash infrastructure/gcp/readsphere.sh librarian YOUR_EMAIL`, then sign out of the library and in again.

The library starts empty. Add books in Librarian, or from Open Library on Discover.

If `open` says that `cloud-run-proxy` is missing, install that component as the message says, and run it again.

To use another region, put `REGION=europe-west1` (for example) before **every** command, not only `setup`.

## Afterwards

| Command | What it does |
| --- | --- |
| `invite EMAIL` | Lets another Google account open the library, and prints the command to send them. They need the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) or Cloud Shell. |
| `uninvite EMAIL` | Takes that away. |
| `setup` | Run it again after changing the code, to put the new version online. |
| `pause`, `resume` | Stop and start the database. Storage is still charged while it is paused. |
| `delete` | Deletes the library and everything in it, after you type the project id. Google keeps a deleted database's name for a while, so setting up again in the same project may be refused at first. |

## How it is put together

- **Cloud Run** runs one container that serves both the site and the API (`WEB_ROOT`), so there is no nginx. It stops when nobody is using it, and the first page after a quiet spell takes some seconds.
- **Cloud SQL** holds the PostgreSQL database. The container reaches it through Google's own connection, and no other network address is allowed in.
- **Cloud Storage** holds the uploaded book files, in a bucket that cannot be made public by accident.
- **Secret Manager** holds the signing key and the database password. The script makes both; they are never shown or saved in the code.

Redis and Neo4j are left out because the application does not use them yet.

## Limits

- One upload can be at most 30 MB, because Cloud Run refuses requests over [32 MiB](https://docs.cloud.google.com/run/quotas).
- The limit on sign-in attempts counts everyone together here, because all visitors arrive through Google. If many people sign in within the same minute, some have to wait.
- There is one small database with daily backups and no standby. Google gives no uptime promise for this size.
