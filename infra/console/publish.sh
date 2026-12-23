#!/usr/bin/env bash
# Build the page and upload it: hashed files first, index.html last, so a visitor never gets a page
# whose files are not there yet.
#
#   AWS_PROFILE=agentic TF=<terraform> bash infra/console/publish.sh         # the dev copy
#   AWS_PROFILE=agentic TF=<terraform> bash infra/console/publish.sh prod    # the public site
#
# data/track_record.json on the public site belongs to the daily job; it is never uploaded or deleted here.
set -euo pipefail
export MSYS_NO_PATHCONV=1 # Git Bash on Windows would turn "/index.html" into a disk path
cd "$(dirname "$0")"
TF=${TF:-terraform}
REGION=${AWS_REGION:-ap-south-1}
case "${1:-dev}" in
  dev) STACK=. ;;
  prod) STACK=../track_record ;;
  *) echo "usage: publish.sh [dev|prod]" >&2; exit 2 ;;
esac
BUCKET=$("$TF" -chdir="$STACK" output -raw site_bucket)
DISTRIBUTION=$("$TF" -chdir="$STACK" output -raw distribution_id)

(cd ../../web && npm ci --no-audit --no-fund && npm run build)
cd ../../web/dist
test ! -e data/track_record.json
aws s3 sync assets "s3://$BUCKET/assets" --region "$REGION" --cache-control "public, max-age=31536000, immutable"
aws s3 sync . "s3://$BUCKET" --region "$REGION" --exclude "assets/*" --exclude index.html --cache-control "public, max-age=300"
aws s3 cp index.html "s3://$BUCKET/index.html" --region "$REGION" --cache-control "no-cache"
aws cloudfront create-invalidation --distribution-id "$DISTRIBUTION" --paths "/index.html" "/data/*" --query Invalidation.Id --output text
