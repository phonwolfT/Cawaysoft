using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

namespace CawaySoftLauncher
{
    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            string baseDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\', '/');
            bool showConsole = false;
            bool checkOnly = false;
            var forwardArgs = new List<string>();

            foreach (string arg in args)
            {
                if (string.Equals(arg, "--console", StringComparison.OrdinalIgnoreCase))
                {
                    showConsole = true;
                }
                else if (string.Equals(arg, "--check", StringComparison.OrdinalIgnoreCase))
                {
                    checkOnly = true;
                }
                else
                {
                    forwardArgs.Add(arg);
                }
            }

            string appEntry = Path.Combine(baseDir, "front", "app.py");
            if (!File.Exists(appEntry))
            {
                ShowError(
                    "No se encontró el proyecto CawaySoft.\n\n" +
                    "Asegúrate de que CawaySoft.exe esté en la carpeta raíz junto a la carpeta 'front'.\n" +
                    "Ruta actual: " + baseDir
                );
                return 2;
            }

            string pythonExe = FindPythonExecutable(baseDir, preferWindowless: !showConsole);
            if (string.IsNullOrEmpty(pythonExe))
            {
                ShowError(
                    "No se encontró un intérprete de Python para iniciar CawaySoft.\n\n" +
                    "Instala Python 3.11 o crea el entorno virtual '.venv' dentro de:\n" + baseDir
                );
                return 3;
            }

            if (checkOnly)
            {
                string checkFile = Path.Combine(baseDir, "front", "output", "launcher_check.txt");
                try
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(checkFile));
                    File.WriteAllText(checkFile, "OK|" + baseDir + "|" + pythonExe);
                }
                catch
                {
                    // Ignorar si no es escribible
                }
                return 0;
            }

            string pyArgs = "-m front.app";
            foreach (string a in forwardArgs)
            {
                pyArgs += " \"" + a.Replace("\"", "\\\"") + "\"";
            }

            var psi = new ProcessStartInfo
            {
                FileName = pythonExe,
                Arguments = pyArgs,
                WorkingDirectory = baseDir,
                UseShellExecute = false,
                CreateNoWindow = !showConsole
            };
            psi.EnvironmentVariables["KMP_DUPLICATE_LIB_OK"] = "TRUE";
            psi.EnvironmentVariables["CUDA_MODULE_LOADING"] = "LAZY";
            psi.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1";

            try
            {
                Process proc = Process.Start(psi);
                if (proc == null)
                {
                    ShowError("No se pudo iniciar el proceso de Python:\n" + pythonExe);
                    return 4;
                }

                // Verificar brevemente si falló inmediatamente al arrancar
                if (proc.WaitForExit(1500) && proc.ExitCode != 0)
                {
                    string logPath = Path.Combine(baseDir, "front", "output", "logs", "cawaysoft.log");
                    ShowError(
                        "CawaySoft se cerró inesperadamente al iniciar (código " + proc.ExitCode + ").\n\n" +
                        "Intérprete usado:\n" + pythonExe + "\n\n" +
                        "Ejecuta 'CawaySoft.bat' para ver el detalle en consola o revisa:\n" + logPath
                    );
                    return proc.ExitCode;
                }

                return 0;
            }
            catch (Exception ex)
            {
                ShowError("Error al iniciar CawaySoft:\n\n" + ex.Message);
                return 5;
            }
        }

        private static string FindPythonExecutable(string baseDir, bool preferWindowless)
        {
            string[] names = preferWindowless
                ? new[] { "pythonw.exe", "python.exe" }
                : new[] { "python.exe", "pythonw.exe" };

            var scriptDirs = new List<string>
            {
                Path.Combine(baseDir, ".venv", "Scripts"),
                Path.Combine(baseDir, "front", ".venv", "Scripts"),
                Path.Combine(baseDir, "venv", "Scripts")
            };

            // Entornos virtuales Pipenv (ej. %USERPROFILE%\.virtualenvs\cawaysoft-*)
            try
            {
                string userProfile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
                string virtualenvsDir = Path.Combine(userProfile, ".virtualenvs");
                if (Directory.Exists(virtualenvsDir))
                {
                    foreach (string dir in Directory.GetDirectories(virtualenvsDir, "cawaysoft-*"))
                    {
                        scriptDirs.Add(Path.Combine(dir, "Scripts"));
                    }
                }
            }
            catch
            {
                // Continuar buscando en PATH
            }

            foreach (string dir in scriptDirs)
            {
                foreach (string exe in names)
                {
                    string candidate = Path.Combine(dir, exe);
                    if (File.Exists(candidate))
                    {
                        return candidate;
                    }
                }
            }

            // Buscar en PATH del sistema
            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? string.Empty;
            foreach (string rawDir in pathEnv.Split(';'))
            {
                string dir = rawDir.Trim().Trim('"');
                if (string.IsNullOrEmpty(dir))
                    continue;
                foreach (string exe in names)
                {
                    try
                    {
                        string candidate = Path.Combine(dir, exe);
                        if (File.Exists(candidate))
                        {
                            // Evitar el stub de Microsoft Store en WindowsApps si no está instalado
                            if (candidate.IndexOf("\\WindowsApps\\", StringComparison.OrdinalIgnoreCase) >= 0)
                                continue;
                            return candidate;
                        }
                    }
                    catch
                    {
                    }
                }
            }

            return null;
        }

        private static void ShowError(string message)
        {
            MessageBox.Show(
                message,
                "CawaySoft - Error de inicio",
                MessageBoxButtons.OK,
                MessageBoxIcon.Error
            );
        }
    }
}
