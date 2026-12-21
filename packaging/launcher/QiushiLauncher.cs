// 求是精排 Windows 启动器：不弹黑框，设置隔离的运行目录后启动内置 Python 服务。
using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("求是精排")]
[assembly: System.Reflection.AssemblyDescription("求是精排 · 离线排书工具")]
[assembly: System.Reflection.AssemblyProduct("求是精排")]
[assembly: System.Reflection.AssemblyVersion("0.3.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("0.3.0.0")]

namespace QiushiReader
{
    internal static class Program
    {
        private static string _logPath;

        private static void Set(string name, string value)
        {
            if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable(name)))
                Environment.SetEnvironmentVariable(name, value);
        }

        private static void Log(string text)
        {
            if (string.IsNullOrEmpty(_logPath)) return;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(_logPath));
                File.AppendAllText(_logPath,
                    DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " [launcher] " + text + Environment.NewLine,
                    new UTF8Encoding(false));
            }
            catch { }
        }

        private static void Fail(string message)
        {
            Log("ERROR: " + message);
            MessageBox.Show(message, "求是精排", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }

        [STAThread]
        private static int Main(string[] args)
        {
            string bundle = AppDomain.CurrentDomain.BaseDirectory.TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
            try
            {
                bool portable = File.Exists(Path.Combine(bundle, "portable.flag"));
                string mode = portable ? "portable" : "installed";
                Environment.SetEnvironmentVariable("QIUSHI_BUNDLE_DIR", bundle);
                Environment.SetEnvironmentVariable("QIUSHI_MODE", mode);
                Environment.SetEnvironmentVariable("PYTHONUTF8", "1");
                Environment.SetEnvironmentVariable("PYTHONIOENCODING", "utf-8");
                Environment.SetEnvironmentVariable("PYTHONNOUSERSITE", "1");

                string data;
                if (portable)
                {
                    data = Path.Combine(bundle, "data");
                }
                else
                {
                    string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                    data = Path.Combine(local, "qiushi-reader");
                }
                Directory.CreateDirectory(data);
                string logs = Path.Combine(data, "logs");
                Directory.CreateDirectory(logs);
                _logPath = Path.Combine(logs, "launcher.log");

                string work = Path.Combine(data, "work");
                string output;
                if (portable)
                {
                    output = Path.Combine(bundle, "output");
                }
                else
                {
                    string docs = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
                    if (string.IsNullOrEmpty(docs)) docs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "Documents");
                    output = Path.Combine(docs, "求是出品");
                }
                Directory.CreateDirectory(work);
                Directory.CreateDirectory(output);
                Set("QIUSHI_DATA_DIR", data);
                Set("QIUSHI_WORK_DIR", work);
                Set("QIUSHI_OUT", output);
                Set("QIUSHI_LOG_FILE", Path.Combine(logs, "app.log"));

                string python = Path.Combine(bundle, "runtime", "pythonw.exe");
                if (!File.Exists(python))
                    throw new FileNotFoundException("缺少内置运行环境 runtime/pythonw.exe。请重新下载完整的安装包或便携包。", python);

                Log("start mode=" + mode + " bundle=" + bundle + " output=" + output);
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = python;
                psi.Arguments = "-X utf8 -m web.app";
                psi.WorkingDirectory = bundle;
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                using (Process process = Process.Start(psi))
                {
                    if (process == null) throw new InvalidOperationException("无法启动内置 Python 服务。");
                    process.WaitForExit();
                    int code = process.ExitCode;
                    Log("exit code=" + code);
                    // 3 = 已有实例，web.app 已把浏览器切到该实例。
                    if (code == 0 || code == 3) return 0;
                    Fail("求是精排未能正常启动（退出码 " + code + "）。\r\n\r\n请先查看日志：\r\n" + _logPath +
                         "\r\n\r\n若组件缺失，请重新下载安装包；若问题仍在，请把日志反馈到项目 Issues。\r\n\r\n网页服务日志：\r\n" +
                         Path.Combine(logs, "app.log"));
                    return code;
                }
            }
            catch (Exception ex)
            {
                Fail("求是精排启动失败：" + ex.Message +
                     "\r\n\r\n请确认安装包已完整解压或重新安装；不要把 exe 单独复制到别处运行。" +
                     (string.IsNullOrEmpty(_logPath) ? "" : "\r\n日志：" + _logPath));
                return 1;
            }
        }
    }
}
