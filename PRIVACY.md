# Privacy policy

StataPilot is a local Windows application. The project maintainer operates no analytics, crash collection, or hosted analysis service. The local server listens on 127.0.0.1 and serves the installed app in a dedicated WebView2 window (or a browser when running from source). It does not require an online account. Other processes on the same machine are not isolated from the local service.

## Data and choices

- Manual analysis uses your own Stata installation. Users can leave API credentials unset and use the application without AI. Commands you run can read files or access external services. Review code first.
- When you ask for AI assistance, the selected service receives your prompt and recent conversation. Depending on the action, variable names and types, observation counts, macros, code, selected analysis, prior results, logs and errors may also be sent. Automated follow-up calls can include output from multiple commands. These may reveal personal data or confidential material. Only send information you have permission to share.
- Settings uses session memory by default. Explicitly choosing Save writes a separate generic credential per provider in Windows Credential Manager for the current Windows user on this PC. Processes running as that user can access it. A session override takes priority over the saved key, then the process environment. The settings response contains status flags only for credentials.
- Close the desktop window to stop its local server. WebView2 stores its profile under %LOCALAPPDATA%/StataPilot/WebView2. Stop source-mode servers with Ctrl+C. Closing a tab does not stop the server. Delete the selected provider’s saved and session keys in Settings or remove StataPilot/API/openai or StataPilot/API/claude in Credential Manager. Uninstalling leaves credentials intact. Remove environment variables and revoke provider keys separately.
- The local session holds data, output and command history. Stata installation preferences are saved in .stata-local.json. The browser uses session storage for the notice display. Exported documents, logs and files created by Stata commands remain on your device until you remove them. Review them before sharing. Clearing the conversation does not delete records already sent to providers.
- KOSIS lookups use the optional korea-stats MCP service at korea-stats-mcp.vercel.app. It receives search terms, region codes, years and statistical table selections. Automated requests can also send public metadata and results to your AI provider. A request for a regional indicator can trigger a lookup even when the word KOSIS is omitted. The optional stata-local integration uses a separately configured local Python environment.
- Installer downloads use GitHub. The source installer downloads dependencies from PyPI. The Windows installer includes its runtime. Other network activity depends on the services and Stata commands you use.

## Third parties

See the [OpenAI API data policy](https://platform.openai.com/docs/guides/your-data), [Anthropic privacy policy](https://www.anthropic.com/legal/privacy), [StataCorp privacy policy](https://www.stata.com/privacy-policy/), [GitHub privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [PyPI privacy notice](https://policies.python.org/pypi.org/Privacy-Notice/). Provider-specific terms, retention and access controls may vary. Contact the respective provider about information held by that service.

For concerns see [Security policy](SECURITY.md). Never attach sensitive data to a public issue.

## 한국어 안내

분석은 사용자 PC에서 실행됩니다. AI 사용을 요청하면 선택한 서비스에 대화와 분석 정보가 전송될 수 있습니다. 외부 전송이 허용되지 않은 자료는 첨부하지 마세요. 자세한 사항은 [이용 안내](DISCLAIMER.md)를 확인하세요.

KOSIS 검색을 사용하면 검색어, 지역, 시점, 통계표 선택 정보가 korea-stats-mcp.vercel.app에 전송됩니다. 지표와 지역을 지정해 다운로드를 요청하면 KOSIS라는 단어를 생략해도 조회할 수 있습니다. 자동 분석은 통계표 정보와 결과를 선택한 AI 서비스로 보낼 수 있습니다.
