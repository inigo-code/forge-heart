// Forge Heart Setup: puts the packed app in its place, then opens it. Built by tools/pack.py with the compiler that is part of Windows.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

static class Setup
{
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hwnd, int what, ref int value, int size);

    const string Name = "Forge Heart";
    static readonly string Place = Environment.GetEnvironmentVariable("FORGE_HEART_AT") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Name);
    static readonly bool Trying = Environment.GetEnvironmentVariable("FORGE_HEART_AT") != null;  // unpacks and looks, changes nothing else

    [STAThread]
    static void Main()
    {
        bool first;
        using (new Mutex(true, "ForgeHeartSetup", out first))
        {
            if (!first) return;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Card());
        }
    }

    static Stream Part(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }

    /// The page inside the app is drawn by this part of Windows. Windows 11 always has it.
    static bool HasWebView()
    {
        const string id = @"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
        foreach (string at in new[] { @"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\", @"HKEY_LOCAL_MACHINE\SOFTWARE\", @"HKEY_CURRENT_USER\Software\" })
        {
            string v = Registry.GetValue(at + id, "pv", null) as string;
            if (!string.IsNullOrEmpty(v) && v != "0.0.0.0") return true;
        }
        return false;
    }

    static void EndOurs(string exe)
    {
        foreach (Process p in Process.GetProcessesByName(Name))
        {
            try
            {
                if (!string.Equals(p.MainModule.FileName, exe, StringComparison.OrdinalIgnoreCase)) continue;
                p.Kill();
                p.WaitForExit(8000);
            }
            catch (Exception) { }
        }
    }

    static void Again(Action what)  // a virus checker may still be reading what was just written
    {
        for (int n = 0; ; n++)
        {
            try { what(); return; }
            catch (IOException) { if (n > 20) throw; }
            catch (UnauthorizedAccessException) { if (n > 20) throw; }
            Thread.Sleep(300);
        }
    }

    static void Work(Action<double> tick)
    {
        string root = Path.GetFullPath(Place), fresh = root + ".new", old = root + ".old", exe = Path.Combine(root, Name + ".exe");
        Directory.CreateDirectory(Path.GetDirectoryName(root));
        if (Directory.Exists(root) && !File.Exists(exe) && Directory.GetFileSystemEntries(root).Length > 0) throw new InvalidOperationException("Something else is in " + root + ".");
        foreach (string d in new[] { fresh, old }) if (Directory.Exists(d)) Again(() => Directory.Delete(d, true));
        using (ZipArchive zip = new ZipArchive(Part("app.zip"), ZipArchiveMode.Read))
        {
            long all = 0, done = 0;
            foreach (ZipArchiveEntry e in zip.Entries) all += e.Length;
            string inside = fresh + Path.DirectorySeparatorChar;
            foreach (ZipArchiveEntry e in zip.Entries)
            {
                string to = Path.GetFullPath(Path.Combine(fresh, e.FullName));
                if (!to.StartsWith(inside, StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException();
                if (e.FullName.EndsWith("/")) { Directory.CreateDirectory(to); continue; }
                Directory.CreateDirectory(Path.GetDirectoryName(to));
                e.ExtractToFile(to, true);
                done += e.Length;
                tick(0.9 * done / Math.Max(1, all));
            }
        }
        EndOurs(exe);
        if (Directory.Exists(root)) Again(() => Directory.Move(root, old));
        try { Again(() => Directory.Move(fresh, root)); }
        catch (Exception) { if (Directory.Exists(old) && !Directory.Exists(root)) Directory.Move(old, root); throw; }
        tick(0.94);
        if (!Trying)
        {
            Process p = Process.Start(new ProcessStartInfo(exe, "settle") { UseShellExecute = false, WorkingDirectory = root });
            if (!p.WaitForExit(120000) || p.ExitCode != 0) throw new InvalidOperationException("It couldn’t be put in the Start menu.");
        }
        tick(1);
        try { if (Directory.Exists(old)) Directory.Delete(old, true); } catch (Exception) { }
        if (!Trying) Process.Start(new ProcessStartInfo(exe) { UseShellExecute = false, WorkingDirectory = root });
    }

    sealed class Card : Form
    {
        readonly PrivateFontCollection fonts = new PrivateFontCollection();
        readonly Color back = Color.FromArgb(0x1c, 0x28, 0x33), ink = Color.FromArgb(0xee, 0xf2, 0xf4), mute = Color.FromArgb(0xa9, 0xb8, 0xc4), act = Color.FromArgb(0xf3, 0xdd, 0x9d), trough = Color.FromArgb(0x0f, 0x17, 0x1e);
        readonly Font head, text;
        readonly Image mark;
        readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval = 15 };
        double shown, goal;
        string title = "Putting Forge Heart on this PC", line = "It opens by itself when it’s ready.";
        bool wrong, over;
        float k = 1;

        public Card()
        {
            Text = Setup.Name + " Setup";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false; MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = back; DoubleBuffered = true; AutoScaleMode = AutoScaleMode.None;
            using (Graphics g = CreateGraphics()) k = g.DpiX / 96f;
            ClientSize = new Size(S(460), S(172));
            head = Letters("head.ttf", 19); text = Letters("text.ttf", 14);
            mark = Image.FromStream(Part("mark.png"));
            timer.Tick += delegate { shown += (goal - shown) * 0.16; if (goal - shown < 0.001) shown = goal; Invalidate(); if (over && shown >= 1) Close(); };
            timer.Start();
        }

        int S(float v) { return (int)Math.Round(v * k); }

        Font Letters(string name, float px)
        {
            using (Stream s = Part(name))
            {
                byte[] all = new byte[s.Length];
                int got = 0; while (got < all.Length) got += s.Read(all, got, all.Length - got);
                IntPtr at = Marshal.AllocCoTaskMem(all.Length);  // GDI+ reads from here for as long as the font is in use
                Marshal.Copy(all, 0, at, all.Length);
                int before = fonts.Families.Length;
                fonts.AddMemoryFont(at, all.Length);
                FontFamily f = null;
                foreach (FontFamily one in fonts.Families) if (f == null || one.Name.IndexOf(name.StartsWith("head") ? "Head" : "Text", StringComparison.OrdinalIgnoreCase) >= 0) f = one;
                foreach (FontStyle style in new[] { FontStyle.Regular, FontStyle.Bold }) if (f.IsStyleAvailable(style)) return new Font(f, px * k, style, GraphicsUnit.Pixel);
                return new Font("Segoe UI", px * k, GraphicsUnit.Pixel);
            }
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            int dark = 1, bar = ColorTranslator.ToWin32(back), words = ColorTranslator.ToWin32(ink);
            DwmSetWindowAttribute(Handle, 20, ref dark, 4);
            DwmSetWindowAttribute(Handle, 34, ref bar, 4); DwmSetWindowAttribute(Handle, 35, ref bar, 4); DwmSetWindowAttribute(Handle, 36, ref words, 4);
        }

        protected override void OnShown(EventArgs e)
        {
            base.OnShown(e);
            if (!HasWebView())
            {
                Fail("This PC needs one more part of Windows", "Install “WebView2 Runtime” from Microsoft’s page, then run this again.");
                try { Process.Start("https://developer.microsoft.com/microsoft-edge/webview2/#download"); } catch (Exception) { }
                return;
            }
            Thread t = new Thread(() =>
            {
                try { Work(v => goal = v); over = true; }
                catch (Exception x) { string why = x is InvalidOperationException ? x.Message : "Restart the PC and run this again."; BeginInvoke((Action)(() => Fail("Forge Heart wasn’t put in place", why))); }
            });
            t.IsBackground = true;
            t.Start();
        }

        void Fail(string a, string b) { wrong = true; title = a; line = b; Invalidate(); }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (!wrong && !over && e.CloseReason == CloseReason.UserClosing) e.Cancel = true;  // it takes seconds, and half of it is no use
            base.OnFormClosing(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias; g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            g.DrawImage(mark, S(28), S(34), S(56), S(56));
            using (StringFormat f = new StringFormat(StringFormat.GenericTypographic))
            using (Brush a = new SolidBrush(ink)) using (Brush b = new SolidBrush(mute))
            {
                g.DrawString(title, head, a, new RectangleF(S(104), S(38), S(336), S(28)), f);
                g.DrawString(line, text, b, new RectangleF(S(104), S(65), S(330), S(46)), f);
            }
            if (wrong) return;
            Bar(g, trough, 1); if (shown > 0.01) Bar(g, act, shown);
        }

        void Bar(Graphics g, Color c, double part)
        {
            float h = S(6), w = Math.Max(h, (float)(S(404) * part)), x = S(28), y = S(126);
            using (GraphicsPath p = new GraphicsPath()) using (Brush b = new SolidBrush(c))
            {
                p.AddArc(x, y, h, h, 90, 180); p.AddArc(x + w - h, y, h, h, 270, 180); p.CloseFigure();
                g.FillPath(b, p);
            }
        }
    }
}
