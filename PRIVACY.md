# Privacy policy

StataPilot is a local Windows application. The project maintainer operates no analytics, crash collection, or hosted analysis service. The local server listens on 127.0.0.1 and serves the application in your browser. It does not require an online account. Other processes on the same machine are not isolated from the local service.

## Data and choices

- Manual analysis uses your own Stata installation. Users can leave API credentials unset and use the application without AI. Commands you run can read files or access external services. Review code first.
- When you ask for AI assistance, the selected service receives your prompt and recent conversation. Depending on the action, variable names and types, observation counts, macros, code, selected analysis, prior results, logs and errors may also be sent. Automated follow-up calls can include output from multiple commands. These may reveal personal data or confidential material. Only send information you have permission to share.
- The application reads credentials from the server process environment or a key entered in Settings. The latter remains in server memory until exit. Stop the server with Ctrl+C to end the session. Remove environment variables separately if needed. Closing a tab does not shut down the server.
- The local session holds data, output and command history. Stata installation preferences are saved in .stata-local.json. The browser uses session storage for the notice display. Exported documents, logs and files created by Stata commands remain on your device until you remove them. Review them before sharing. Clearing the conversation does not delete records already sent to providers.
- Downloads use GitHub. The source installer downloads dependencies from PyPI. The Windows installer includes its runtime. Other network activity depends on the services and Stata commands you use.

## Third parties

See the [OpenAI API data policy](https://platform.openai.com/docs/guides/your-data), [Anthropic privacy policy](https://www.anthropic.com/legal/privacy), [StataCorp privacy policy](https://www.stata.com/privacy-policy/), [GitHub privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [PyPI privacy notice](https://policies.python.org/pypi.org/Privacy-Notice/). Provider-specific terms, retention and access controls may vary. Contact the respective provider about information held by that service.

For concerns see [Security policy](SECURITY.md). Never attach sensitive data to a public issue.

## 한국어 안내

분석은 사용자 PC에서 실행됩니다. AI 사용을 요청하면 선택한 서비스에 대화와 분석 정보가 전송될 수 있습니다. 외부 전송이 허용되지 않은 자료는 첨부하지 마세요. 자세한 사항은 [이용 안내](DISCLAIMER.md)를 확인하세요.
