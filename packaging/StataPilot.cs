using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyProduct("StataPilot")]
[assembly: AssemblyTitle("StataPilot")]
[assembly: AssemblyVersion("0.3.0.6")]
[assembly: AssemblyInformationalVersion("0.3.0-beta.6")]

sealed class Pilot : Form {
    readonly WebView2 web = new WebView2();
    readonly Process backend = new Process();
    readonly Label status = new Label {
        Text = "StataPilot   ·   Stata 연결 중…", Dock = DockStyle.Fill,
        TextAlign = ContentAlignment.MiddleCenter, BackColor = Color.White,
        ForeColor = Color.FromArgb(54,93,233), Font = new Font("Malgun Gothic", 15)
    };
    bool started, closing, ready;
    int downloads;

    [STAThread]
    static void Main() {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Pilot());
    }

    Pilot() {
        Text = "StataPilot";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        MinimumSize = new Size(920,640);
        Size = new Size(1440,940);
        StartPosition = FormStartPosition.CenterScreen;
        WindowState = FormWindowState.Maximized;
        web.Dock = DockStyle.Fill;
        Controls.Add(web);
        Controls.Add(status);
        status.BringToFront();
        Shown += Start;
    }

    async void Start(object sender, EventArgs args) {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        try {
            var folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                      "StataPilot", "WebView2");
            var env = await CoreWebView2Environment.CreateAsync(null, folder);
            if (closing) return;
            await web.EnsureCoreWebView2Async(env);
            if (closing) return;
            var core = web.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreBrowserAcceleratorKeysEnabled = false;
            core.Settings.IsWebMessageEnabled = true;
            core.Settings.AreHostObjectsAllowed = false;
            core.Settings.IsPasswordAutosaveEnabled = false;
            core.Settings.IsGeneralAutofillEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.NewWindowRequested += (s,e) => e.Handled = true;
            core.PermissionRequested += (s,e) => e.State = CoreWebView2PermissionState.Deny;
            core.DownloadStarting += Save;
            var url = new TaskCompletionSource<string>();
            backend.StartInfo = new ProcessStartInfo {
                FileName = Path.Combine(root, "runtime", "python.exe"),
                Arguments = "-I -B -X utf8 -u launch.py --desktop --no-browser",
                WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardInput = true, RedirectStandardError = true
            };
            backend.OutputDataReceived += (s,e) => {
                if (e.Data != null && e.Data.StartsWith("http://127.0.0.1:"))
                    url.TrySetResult(e.Data);
            };
            backend.EnableRaisingEvents = true;
            backend.Exited += (s,e) => {
                url.TrySetResult(null);
                if (IsHandleCreated && !closing) BeginInvoke((Action)(() => {
                    if (!closing) Text = "StataPilot · 분석 서버가 종료되었습니다";
                }));
            };
            started = backend.Start();
            backend.BeginOutputReadLine();
            backend.BeginErrorReadLine();
            if (await Task.WhenAny(url.Task, Task.Delay(90000)) != url.Task)
                throw new TimeoutException();
            if (closing) return;
            Uri uri;
            if (!Uri.TryCreate(await url.Task, UriKind.Absolute, out uri) ||
                uri.Host != "127.0.0.1" || uri.Scheme != "http" || uri.AbsolutePath != "/")
                throw new InvalidOperationException();
            core.NavigationStarting += (s,e) => {
                if (e.Uri.Split('#')[0] != uri.AbsoluteUri || (ready && e.Uri == uri.AbsoluteUri))
                    e.Cancel = true;
            };
            core.NavigationCompleted += (s,e) => {
                if (e.IsSuccess) { ready = true; status.Hide(); }
                else if (!ready) status.Text = "화면을 열 수 없습니다. 앱을 다시 실행하세요.";
            };
            core.WebMessageReceived += (s,e) => {
                if (e.Source.Split('#')[0] != uri.AbsoluteUri) return;
                string message;
                try { message = e.TryGetWebMessageAsString(); } catch (ArgumentException) { return; }
                if (message == "notebook-pdf") BeginInvoke((Action)SavePdf);
                else BeginInvoke((Action)(() => FileCommand(message)));
            };
            await core.AddScriptToExecuteOnDocumentCreatedAsync("window.pilotDesktop=true;window.pilotPdf=true");
            core.Navigate(uri.AbsoluteUri);
        } catch (Exception ex) {
            if (closing) return;
            string msg = ex is WebView2RuntimeNotFoundException ?
                "Microsoft Edge WebView2 Runtime을 설치한 뒤 다시 실행하세요." :
                "앱을 시작하지 못했습니다. 설치 파일을 확인하세요. (" + ex.GetType().Name + ")";
            MessageBox.Show(this, msg, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
        }
    }

    // Only native dialogs choose paths. Never accept paths from web content.
    readonly string[] paths = new string[2];
    readonly DateTime[] written = new DateTime[2];
    readonly System.Web.Script.Serialization.JavaScriptSerializer json =
        new System.Web.Script.Serialization.JavaScriptSerializer { MaxJsonLength = 128 * 1024 * 1024 };
    void FileCommand(string message) {
        if (closing || !ready) return;
        string[] request = message.Split(new char[]{'\n'}, 3);
        if (request.Length != 3 || (request[1] != "do" && request[1] != "md")) return;
        string action = request[0], ext = request[1];
        int i = ext == "md" ? 1 : 0;
        string filter = i == 1 ? "Markdown (*.md)|*.md" : "Stata Do-file (*.do)|*.do";
        string path = paths[i], result = "cancel", text = "";
        try {
            if (action == "exit") { Close(); return; }
            if (action == "new") {
                path = null;
            } else if (action == "open") {
                using (var dialog = new OpenFileDialog { Filter = filter, RestoreDirectory = true }) {
                    if (dialog.ShowDialog(this) != DialogResult.OK) return;
                    path = dialog.FileName;
                    if (!String.Equals(Path.GetExtension(path), "."+ext, StringComparison.OrdinalIgnoreCase))
                        throw new IOException();
                    text = File.ReadAllText(path, new System.Text.UTF8Encoding(false,true));
                }
            } else if (action == "save" || action == "as") {
                if (action == "as" || path == null) {
                    using (var dialog = new SaveFileDialog { Filter = filter, DefaultExt = ext,
                        FileName = path == null ? "analysis."+ext : Path.GetFileName(path),
                        AddExtension = true, OverwritePrompt = true, RestoreDirectory = true }) {
                        if (path != null) dialog.InitialDirectory = Path.GetDirectoryName(path);
                        if (dialog.ShowDialog(this) != DialogResult.OK) return;
                        path = dialog.FileName;
                    }
                } else if (File.GetLastWriteTimeUtc(path) != written[i] &&
                    MessageBox.Show(this,"디스크에서 변경된 파일을 덮어쓸까요?", "StataPilot",
                        MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
                if (!String.Equals(Path.GetExtension(path), "."+ext, StringComparison.OrdinalIgnoreCase))
                    throw new IOException();
                string tmp = Path.Combine(Path.GetDirectoryName(path), ".statapilot-"+Guid.NewGuid()+".tmp");
                try {
                    File.WriteAllText(tmp,request[2],new System.Text.UTF8Encoding(false,true));
                    if (File.Exists(path)) File.Replace(tmp,path,null);
                    else File.Move(tmp,path);
                } finally { if (File.Exists(tmp)) File.Delete(tmp); }
            } else return;
            paths[i] = path;
            if (path != null) written[i] = File.GetLastWriteTimeUtc(path);
            result = "ok";
        } catch (Exception) { result = "error"; }
        finally {
            if (!closing) web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new {
                result, text, name = path == null ? "analysis."+ext : Path.GetFileName(path)
            }));
        }
    }

    bool printing;
    async void SavePdf() {
        if (closing || !ready || printing) return;
        printing = true;
        downloads++;
        string result = "cancel", tmp = null;
        try {
            using (var dialog = new SaveFileDialog {
                Filter = "PDF (*.pdf)|*.pdf", FileName = "notebook.pdf",
                DefaultExt = "pdf", AddExtension = true, RestoreDirectory = true,
                OverwritePrompt = true
            }) {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                string path = dialog.FileName;
                if (!String.Equals(Path.GetExtension(path), ".pdf", StringComparison.OrdinalIgnoreCase))
                    throw new IOException();
                var core = web.CoreWebView2;
                var settings = core.Environment.CreatePrintSettings();
                settings.ShouldPrintHeaderAndFooter = false;
                settings.ShouldPrintBackgrounds = true;
                settings.PageWidth = 210.0 / 25.4;
                settings.PageHeight = 297.0 / 25.4;
                settings.MarginTop = settings.MarginBottom = 0;
                settings.MarginLeft = settings.MarginRight = 0;
                tmp = Path.Combine(Path.GetDirectoryName(path), ".statapilot-"+Guid.NewGuid()+".pdf");
                if (!await core.PrintToPdfAsync(tmp, settings) || new FileInfo(tmp).Length < 100)
                    throw new IOException();
                if (File.Exists(path)) File.Replace(tmp,path,null);
                else File.Move(tmp,path);
                result = "ok";
            }
        } catch (Exception) { result = "error"; }
        finally {
            try { if (tmp != null && File.Exists(tmp)) File.Delete(tmp); } catch (Exception) {}
            downloads--;
            printing = false;
            if (!closing) web.CoreWebView2.PostWebMessageAsJson(json.Serialize(new { pdf = result }));
        }
    }

    void Save(object sender, CoreWebView2DownloadStartingEventArgs e) {
        var deferral = e.GetDeferral();
        e.Handled = true;
        BeginInvoke((Action)(() => {
            try {
                using (var dialog = new SaveFileDialog()) {
                    dialog.FileName = Path.GetFileName(e.ResultFilePath);
                    dialog.DefaultExt = Path.GetExtension(dialog.FileName).TrimStart('.');
                    dialog.RestoreDirectory = true;
                    dialog.OverwritePrompt = true;
                    if (dialog.ShowDialog(this) != DialogResult.OK) { e.Cancel = true; return; }
                    e.ResultFilePath = dialog.FileName;
                    var op = e.DownloadOperation;
                    downloads++;
                    bool done = false;
                    op.StateChanged += (s,a) => {
                        if (done || op.State == CoreWebView2DownloadState.InProgress) return;
                        done = true;
                        downloads--;
                        if (op.State == CoreWebView2DownloadState.Interrupted)
                            Text = "StataPilot · 저장 실패, 다시 시도하세요";
                        else Text = "StataPilot";
                    };
                }
            } catch { e.Cancel = true; Text = "StataPilot · 저장 실패"; }
            finally { deferral.Complete(); }
        }));
    }

    protected override void OnFormClosing(FormClosingEventArgs e) {
        if (ready && e.CloseReason == CloseReason.UserClosing) {
            if (downloads > 0) {
                MessageBox.Show(this, "파일 저장이 끝난 후 다시 시도하세요.");
                e.Cancel = true; return;
            }
            if (MessageBox.Show(this, "Stata 세션을 종료할까요? 저장하지 않은 작업은 사라집니다.",
                "StataPilot", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                MessageBoxDefaultButton.Button2) != DialogResult.Yes) { e.Cancel = true; return; }
        }
        closing = true;
        if (started) {
            try { backend.StandardInput.Close(); } catch (IOException) {}
        }
        base.OnFormClosing(e);
    }
}
