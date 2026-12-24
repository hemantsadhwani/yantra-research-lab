# People and teams: add, move, remove

For the admin of the console. Sign-in runs on the dev copy only (24 Dec 2026).

```bash
export AWS_PROFILE=agentic AWS_REGION=ap-south-1
POOL=$(terraform -chdir=infra/console output -raw user_pool)
```

## Add a person
```bash
aws cognito-idp admin-create-user --user-pool-id $POOL --username asha \
  --user-attributes Name=email,Value=<address> Name=email_verified,Value=true
aws cognito-idp admin-add-user-to-group --user-pool-id $POOL --username asha --group-name team-north
```
Cognito mails a first password. It must be changed within 3 days. Without a team, the person works alone.

## Add a team
Add its name to `teams` in `infra/console/variables.tf`, then plan and apply. Two people in one team share all kept studies.
**Never use an old team's name again:** the new team would see what the old one kept, for up to a year.

## Move a person to another team
```bash
aws cognito-idp admin-remove-user-from-group --user-pool-id $POOL --username asha --group-name team-north
aws cognito-idp admin-add-user-to-group --user-pool-id $POOL --username asha --group-name team-south
```
Remove first: a person in two teams is refused. The old team ends when the token does, within 60 minutes.
Kept studies stay with the old team.

## Remove a person
```bash
aws cognito-idp admin-delete-user --user-pool-id $POOL --username asha
```
A token already given out works until it ends, within 60 minutes. To stop everybody at once, switch sign-in off.

## Switch sign-in off
```bash
terraform -chdir=infra/console apply -var sign_in=false
```
Only the public demo is left. Accounts and kept studies stay, and `sign_in=true` brings them back.

## Test two teams on a real deployment
Make two people, one in `team-north` and one in `team-south`. Set a password with
`aws cognito-idp admin-set-user-password --permanent`. Then, for about two US cents:
```bash
cd web && BASE_URL=https://<console> PEOPLE='{"<north>":"<password>","<south>":"<password>"}' \
  npx playwright test --project=real teams
```
Remove both people after the test.
