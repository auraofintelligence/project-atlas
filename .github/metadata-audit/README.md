# Repository About update

This one-off GitHub Actions job completes the reviewed December 2026 About changes for 22 public repositories owned by auraofintelligence. It updates only descriptions, homepage links and additive topics. Existing topics remain, including island names. Private, archived, disabled and unexpected repository identities stop the job before writes.

The job starts in preview mode. A live run requires a short-lived fine-grained personal access token stored as the project-atlas Actions secret `REPOSITORY_METADATA_TOKEN`. Never paste the token into a chat, issue, source file, plan or workflow. The ordinary Actions token does not have the Administration permission required for these edits.

1. Open the pre-filled token form: https://github.com/settings/personal-access-tokens/new?name=About%20updates&description=One-off%20reviewed%20About%20updates%20for%2022%20public%20repositories&target_name=auraofintelligence&expires_in=1&administration=write
2. Under Repository access, choose **Only select repositories** and select the 22 names in `plan.json`. The form pre-fills the account, one-day expiry and Administration read/write permission. Metadata read access is automatic. Leave other permissions unset.
3. Generate the token and copy it. Keep that tab open until it has been saved as an Actions secret.
4. Open https://github.com/auraofintelligence/project-atlas/settings/secrets/actions/new . Name the secret `REPOSITORY_METADATA_TOKEN`, paste the token into Secret, and click **Add secret**.
5. Tell the assistant the secret has been saved. Do not send its value. The assistant changes this reviewed plan's `apply` field to true, which starts the one-off cloud run. Alternatively, open the **Reviewed repository About updates** workflow, choose **Run workflow**, and enable **Apply the reviewed changes**.

The token's Administration permission is broader than these three About fields because GitHub does not offer a narrower write permission for them. Scope it to the selected repositories and the one-day expiry. After verification, remove the temporary Actions secret and revoke the token at https://github.com/settings/personal-access-tokens .

The runner checks current descriptions and links against the prepared snapshot before changing them. If another editor has changed a field, that repository is left for review. New topics are merged with a fresh topic read. When all requested additions do not fit GitHub's 20-topic limit, existing topics stay and the remaining additions appear as deferred in the run summary. No repository visibility, security, branch, access or website files are changed.

## Selected repositories

- `Coimas-Opportunity-Engine`
- `redlands-mayoral-campaign`
- `Sandy-Sports-Club`
- `PLFC-members-club`
- `carnival-of-opportunities`
- `p4a-xyz-committees-inquiries`
- `straddie-noticeboard-cloudflare`
- `missing-middle-command-centre`
- `joyful-responsible-abundance`
- `aura-civic-establishment`
- `p4a-membership`
- `australian-legal-engine`
- `australian-law-2012-lukes-relevance`
- `ready-set-co-op-cultural-intelligence-node`
- `ready-set-co-op-trust-hub`
- `auraofintelligence.github.io`
- `moreton-bay-community-wealth-and-mutuals`
- `strange-but-true`
- `outreach-cms`
- `project-atlas`
- `p4a-xyz-cinema`
- `sandworm-subterranean-systems`

The plan and runner are public source under the repository's existing Strange But True Public Source Licence. Credentials are not included.
