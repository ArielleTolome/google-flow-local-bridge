# Operating the issue relay

The production Vercel project is `flow-bridge-reports`. Deploy from the bridge folder with the Other preset. Only upload `api/report.py`, `flow_reports.py` and `extension/manifest.json`. Run `python3 -m unittest test_report_api` first. The bridge ZIP and GitHub release workflow do not deploy this service.

Set `FLOW_ISSUES_TOKEN` as a sensitive production environment variable and redeploy after adding or rotating it. Use a fine-grained GitHub token owned by ArielleTolome restricted to `ArielleTolome/google-flow-local-bridge` with Issues read and write. The relay looks for reports by this owner. Never ship the token in a client or a source file.

GET [the endpoint](https://flow-bridge-reports.vercel.app/api/report) to check whether the variable is present. This does not test access. When the token is missing, valid submissions return 503 and stay queued on the client.

Each warm instance accepts up to 10 requests per source IP and 40 total per minute. The relay checks GitHub for recent reports, limits new open issues to ten per hour and waits five minutes between comments on each issue. These checks are best effort. Concurrent instances can race and anonymous reports can be fabricated. Revoke the token to stop writes immediately.
