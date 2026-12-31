#!/usr/bin/env bash
# A small private test of ReadSphere on Google Cloud. See docs/GOOGLE_CLOUD.md.
set -euo pipefail

usage() {
  cat <<'TEXT'
Usage: bash infrastructure/gcp/readsphere.sh COMMAND

  setup             create everything, or finish or update what is already there
  open              open the library through your own Google sign-in, on port 8080
  librarian EMAIL   make a registered reader a librarian
  invite EMAIL      let another Google account open the library
  uninvite EMAIL    take that away again
  pause, resume     stop and start the database, which is most of the cost
  delete            delete the library and everything in it

Settings, all optional:  PROJECT=your-project-id  REGION=us-central1
TEXT
}

PROJECT="${PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${REGION:-us-central1}"
NAME=readsphere
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

say() { printf '\n==> %s\n' "$*"; }
stop() {
  printf '\n%s\n' "$*" >&2
  exit 1
}
g() { gcloud --project="$PROJECT" --quiet "$@"; }
exists() { g "$@" >/dev/null 2>&1; }
# A new account can take a minute to be known everywhere.
patiently() {
  for _ in 1 2 3 4 5 6; do
    "$@" >/dev/null 2>&1 && return
    sleep "${PATIENCE:-10}"
  done
  "$@" >/dev/null
}
random() { python3 -c 'import secrets; print(secrets.token_urlsafe(48))'; }
check_email() {
  [[ "${1:-}" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || stop "Give one email address after the command."
}

[[ $# -ge 1 ]] || { usage; exit 1; }
case "$1" in setup | open | librarian | invite | uninvite | pause | resume | delete) ;; *) usage; exit 1 ;; esac
[[ -n "$PROJECT" && "$PROJECT" != "(unset)" ]] ||
  stop "Choose a project first: gcloud config set project YOUR_PROJECT_ID"

APP_ACCOUNT="$NAME-app@$PROJECT.iam.gserviceaccount.com"
BUILD_ACCOUNT="$NAME-build@$PROJECT.iam.gserviceaccount.com"
BUCKET="$PROJECT-$NAME-books"
BUILD_BUCKET="$PROJECT-$NAME-build"
DATABASE="$PROJECT:$REGION:$NAME"
IMAGES="$REGION-docker.pkg.dev/$PROJECT/$NAME/app"
SECRETS="SECRET_KEY=$NAME-secret-key:latest,DATABASE_URL=$NAME-database-url:latest"

setup() {
  cat <<TEXT
This sets up a private library in the Google Cloud project "$PROJECT", region $REGION:

  - a web service that only Google accounts you invite can reach
  - a small PostgreSQL database, private storage for book files, and two generated secrets

It costs money. The database is charged for as long as it runs, about US\$10 a month at Google's
list price for us-central1. "pause" stops most of that. Nothing is made public.
TEXT
  local answer
  read -r -p "Type yes to go ahead: " answer
  [[ "$answer" == yes ]] || stop "Nothing was changed."
  [[ "$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null)" == True ]] ||
    stop "Billing is not on for $PROJECT, or you may not see it. Turn it on in the Google Cloud console, then run setup again."

  say "Turning on the Google Cloud services it uses"
  g services enable run.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com \
    artifactregistry.googleapis.com cloudbuild.googleapis.com storage.googleapis.com iam.googleapis.com

  say "Two service accounts, each allowed only what it needs"
  exists iam service-accounts describe "$APP_ACCOUNT" ||
    g iam service-accounts create "$NAME-app" --display-name="ReadSphere"
  exists iam service-accounts describe "$BUILD_ACCOUNT" ||
    g iam service-accounts create "$NAME-build" --display-name="ReadSphere builds"
  patiently g projects add-iam-policy-binding "$PROJECT" --condition=None \
    --member="serviceAccount:$APP_ACCOUNT" --role=roles/cloudsql.client
  patiently g projects add-iam-policy-binding "$PROJECT" --condition=None \
    --member="serviceAccount:$BUILD_ACCOUNT" --role=roles/logging.logWriter

  say "Two private buckets: one for book files, one for the source being built"
  local bucket
  for bucket in "$BUCKET" "$BUILD_BUCKET"; do
    exists storage buckets describe "gs://$bucket" ||
      g storage buckets create "gs://$bucket" --location="$REGION" \
        --uniform-bucket-level-access --public-access-prevention
  done
  patiently g storage buckets add-iam-policy-binding "gs://$BUCKET" \
    --member="serviceAccount:$APP_ACCOUNT" --role=roles/storage.objectUser
  patiently g storage buckets add-iam-policy-binding "gs://$BUILD_BUCKET" \
    --member="serviceAccount:$BUILD_ACCOUNT" --role=roles/storage.objectViewer

  say "The database (the first time, this takes about ten minutes)"
  exists sql instances describe "$NAME" ||
    g sql instances create "$NAME" --database-version=POSTGRES_16 --edition=enterprise \
      --tier=db-f1-micro --region="$REGION" --storage-size=10 --no-storage-auto-increase \
      --backup-start-time=02:00
  exists sql databases describe "$NAME" --instance="$NAME" ||
    g sql databases create "$NAME" --instance="$NAME"

  say "Secrets, made here and kept in Secret Manager"
  exists secrets describe "$NAME-secret-key" ||
    random | tr -d '\n' | g secrets create "$NAME-secret-key" --data-file=-
  if ! exists secrets describe "$NAME-database-url"; then
    local password
    password="$(random)"
    if exists sql users describe "$NAME" --instance="$NAME"; then
      g sql users set-password "$NAME" --instance="$NAME" --password="$password"
    else
      g sql users create "$NAME" --instance="$NAME" --password="$password"
    fi
    printf 'postgresql+psycopg://%s:%s@/%s?host=/cloudsql/%s' "$NAME" "$password" "$NAME" "$DATABASE" |
      g secrets create "$NAME-database-url" --data-file=-
  fi
  local secret
  for secret in "$NAME-secret-key" "$NAME-database-url"; do
    patiently g secrets add-iam-policy-binding "$secret" \
      --member="serviceAccount:$APP_ACCOUNT" --role=roles/secretmanager.secretAccessor
  done

  say "Building the app"
  exists artifacts repositories describe "$NAME" --location="$REGION" ||
    g artifacts repositories create "$NAME" --location="$REGION" --repository-format=docker
  patiently g artifacts repositories add-iam-policy-binding "$NAME" --location="$REGION" \
    --member="serviceAccount:$BUILD_ACCOUNT" --role=roles/artifactregistry.writer
  local image
  image="$IMAGES:$(date -u +%Y%m%d-%H%M%S)"
  g builds submit "$ROOT" --config="$ROOT/infrastructure/gcp/cloudbuild.yaml" \
    --ignore-file=infrastructure/gcp/gcloudignore \
    --gcs-source-staging-dir="gs://$BUILD_BUCKET/source" --substitutions="_IMAGE=$image" \
    --service-account="projects/$PROJECT/serviceAccounts/$BUILD_ACCOUNT"

  say "Starting it, closed to everyone but the accounts you invite"
  # One instance: sign-in limits are counted in its memory. The processor stays on after a reply,
  # because files are read in the background. Google refuses requests over 32 MiB.
  g run deploy "$NAME" --image="$image" --region="$REGION" --service-account="$APP_ACCOUNT" \
    --no-allow-unauthenticated --max-instances=1 --min-instances=0 --no-cpu-throttling \
    --cpu=1 --memory=1Gi --execution-environment=gen2 --set-cloudsql-instances="$DATABASE" \
    --add-volume="name=books,type=cloud-storage,bucket=$BUCKET,mount-options=uid=10001;gid=10001" \
    --add-volume-mount=volume=books,mount-path=/books \
    --set-secrets="$SECRETS" \
    --set-env-vars=APP_ENV=production,STORAGE_ROOT=/books,MAX_UPLOAD_BYTES=31457280
  invite "$(gcloud config get-value account 2>/dev/null)"

  cat <<'TEXT'

Your private library is running. Next:
  1. bash infrastructure/gcp/readsphere.sh open
  2. In the library, create an account for yourself.
  3. bash infrastructure/gcp/readsphere.sh librarian THE_EMAIL_YOU_USED
TEXT
}

open_library() {
  cat <<TEXT
Leave this running while you use the library, and press Ctrl+C when you have finished.
  In Cloud Shell:       choose Web Preview, then "Preview on port 8080".
  On your own computer: open http://localhost:8080
TEXT
  gcloud run services proxy "$NAME" --project="$PROJECT" --region="$REGION" --port=8080
}

librarian() {
  check_email "${1:-}"
  local image
  image="$(g run services describe "$NAME" --region="$REGION" \
    --format='value(spec.template.spec.containers[0].image)')"
  g run jobs deploy "$NAME-librarian" --image="$image" --region="$REGION" \
    --service-account="$APP_ACCOUNT" --set-cloudsql-instances="$DATABASE" \
    --set-secrets="$SECRETS" --set-env-vars=APP_ENV=production --max-retries=0 \
    --command=python --args="-m,scripts.promote_librarian,$1" --execute-now --wait ||
    stop "That did not work. Check that $1 has an account in the library, and that it is not paused."
  g run jobs delete "$NAME-librarian" --region="$REGION"
  say "$1 is a librarian. They should sign out and in again."
}

# To open the service, an account has to find its address (viewer) and to call it (invoker).
invite() {
  check_email "${1:-}"
  local role
  for role in roles/run.viewer roles/run.invoker; do
    g run services add-iam-policy-binding "$NAME" --region="$REGION" --member="user:$1" --role="$role" >/dev/null
  done
  say "$1 can open the library, by running this in Cloud Shell or on their own computer:"
  echo "gcloud run services proxy $NAME --project=$PROJECT --region=$REGION --port=8080"
}

uninvite() {
  check_email "${1:-}"
  local role
  for role in roles/run.viewer roles/run.invoker; do
    g run services remove-iam-policy-binding "$NAME" --region="$REGION" --member="user:$1" --role="$role" >/dev/null
  done
  say "$1 can no longer open the library. Their reader account inside it is still there."
}

delete_all() {
  local answer
  echo "This deletes the library in \"$PROJECT\" for good: every account, book, note and uploaded file."
  read -r -p "Type the project id to go ahead: " answer
  [[ "$answer" == "$PROJECT" ]] || stop "Nothing was deleted."
  ! exists run services describe "$NAME" --region="$REGION" || g run services delete "$NAME" --region="$REGION"
  ! exists sql instances describe "$NAME" || g sql instances delete "$NAME"
  local bucket secret account
  for bucket in "$BUCKET" "$BUILD_BUCKET"; do
    ! exists storage buckets describe "gs://$bucket" || g storage rm --recursive "gs://$bucket"
  done
  for secret in "$NAME-secret-key" "$NAME-database-url"; do
    ! exists secrets describe "$secret" || g secrets delete "$secret"
  done
  ! exists artifacts repositories describe "$NAME" --location="$REGION" ||
    g artifacts repositories delete "$NAME" --location="$REGION"
  g projects remove-iam-policy-binding "$PROJECT" --condition=None \
    --member="serviceAccount:$APP_ACCOUNT" --role=roles/cloudsql.client >/dev/null 2>&1 || true
  g projects remove-iam-policy-binding "$PROJECT" --condition=None \
    --member="serviceAccount:$BUILD_ACCOUNT" --role=roles/logging.logWriter >/dev/null 2>&1 || true
  for account in "$APP_ACCOUNT" "$BUILD_ACCOUNT"; do
    ! exists iam service-accounts describe "$account" || g iam service-accounts delete "$account"
  done
  say "Deleted. The Google Cloud services it turned on are still on, and cost nothing by themselves."
}

case "$1" in
  setup) setup ;;
  open) open_library ;;
  librarian) librarian "${2:-}" ;;
  invite) invite "${2:-}" ;;
  uninvite) uninvite "${2:-}" ;;
  pause)
    g sql instances patch "$NAME" --activation-policy=NEVER
    say "Paused. The library cannot be used until you run resume. Storage is still charged."
    ;;
  resume)
    g sql instances patch "$NAME" --activation-policy=ALWAYS
    say "Running again."
    ;;
  delete) delete_all ;;
esac
