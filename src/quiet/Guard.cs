using System;
using System.IO;
using System.IO.MemoryMappedFiles;
using System.Threading;
using System.Drawing;
using System.Diagnostics;
using System.Windows.Forms;
using Clock = System.Windows.Forms.Timer;

[assembly:System.Reflection.AssemblyTitle("微信转发自动收起")]
[assembly:System.Reflection.AssemblyDescription("仅在电脑微信转发产生新包时最小化刚唤起的 WorkBuddy 主窗口")]
[assembly:System.Reflection.AssemblyVersion("1.0.0.0")]

internal static class Startup
{
    internal static readonly string Link = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.Startup), "WeChat Inbox - Quiet.lnk");
    internal static bool Ours()
    {
        if (!File.Exists(Link))
            return false;
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic lnk = shell.CreateShortcut(Link);
        return String.Equals((string)lnk.TargetPath, Application.ExecutablePath,
                             StringComparison.OrdinalIgnoreCase) &&
               String.IsNullOrEmpty((string)lnk.Arguments);
    }
    internal static bool Enable(bool on)
    {
        if (File.Exists(Link) && !Ours())
            return false;
        if (on && !File.Exists(Link))
        {
            dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            dynamic lnk = shell.CreateShortcut(Link);
            lnk.TargetPath = Application.ExecutablePath;
            lnk.WorkingDirectory = AppDomain.CurrentDomain.BaseDirectory;
            lnk.Description = "仅在微信转发后自动收起 WorkBuddy。可从托盘暂停或退出";
            lnk.IconLocation = Application.ExecutablePath + ",0";
            lnk.Save();
        }
        else if (!on && Ours())
            File.Delete(Link);
        return Ours() == on;
    }
}

internal sealed class Guard : ApplicationContext
{
    const string Key = @"Local\WeChatInbox_Quiet_1_";
    readonly Rule rule = new Rule();
    readonly Stopwatch watch = Stopwatch.StartNew();
    readonly string inbox = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
                                         @".workbuddy\app\tmp\chat-history");
    readonly Clock quick = new Clock { Interval = 16 }, upkeep = new Clock { Interval = 5000 };
    readonly Control dispatch = new Control();
    readonly NotifyIcon tray = new NotifyIcon();
    readonly ContextMenuStrip menu = new ContextMenuStrip();
    readonly ToolStripMenuItem pause = new ToolStripMenuItem("暂停自动收起");
    readonly ToolStripMenuItem login = new ToolStripMenuItem("登录时启动");
    readonly ToolStripMenuItem status = new ToolStripMenuItem("正在准备") { Enabled = false };
    readonly WindowInfo.OnFocus callback;
    readonly MemoryMappedFile map;
    readonly MemoryMappedViewAccessor
        counters; // Session-only counts. Never stores paths, messages or titles.
    readonly EventWaitHandle end;
    readonly RegisteredWaitHandle stop;
    FileSystemWatcher watcher;
    IntPtr hook = IntPtr.Zero;
    IntPtr active = IntPtr.Zero, checking = IntPtr.Zero;
    long sentAt, expiry;
    DateTime bound;
    bool paused, quitting;
    int arrivals, openings, attempts, confirmed;
    string last = "";
    Guard()
    {
        dispatch.CreateControl();
        var created = dispatch.Handle;
        end = new EventWaitHandle(false, EventResetMode.AutoReset, Key + "End");
        stop = ThreadPool.RegisterWaitForSingleObject(end, (o, t) => Queue(() => ExitThread()), null,
                                                      Timeout.Infinite, true);
        map = MemoryMappedFile.CreateNew(Key + "State", 40);
        counters = map.CreateViewAccessor(0, 40);
        callback = ForegroundChanged;
        menu.Items.Add(new ToolStripMenuItem("微信转发自动收起") { Enabled = false });
        menu.Items.Add(status);
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add(pause);
        menu.Items.Add(login);
        menu.Items.Add("退出本次运行", null, (s, e) => ExitThread());
        menu.Opening += (s, e) =>
        {
            try
            {
                login.Checked = Startup.Ours();
            }
            catch
            {
                login.Enabled = false;
            }
        };
        pause.Click += (s, e) => SetPaused(!paused);
        login.Click += (s, e) =>
        {
            try
            {
                if (Startup.Enable(!login.Checked))
                    return;
            }
            catch
            {
            }
            tray.ShowBalloonTip(3500, "微信转发自动收起", "未能修改登录启动项，请检查当前用户的启动文件夹。",
                                ToolTipIcon.Warning);
        };
        tray.ContextMenuStrip = menu;
        tray.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        tray.Visible = true;
        quick.Tick += (s, e) => Tick();
        upkeep.Tick += (s, e) => EnsureListening();
        SetPaused(false);
    }
    void Queue(Action task)
    {
        try
        {
            if (!quitting)
                dispatch.BeginInvoke(task);
        }
        catch (InvalidOperationException)
        {
        }
    }
    void UpdateStatus()
    {
        bool ready = !paused && watcher != null && hook != IntPtr.Zero;
        status.Text = paused            ? "已暂停"
                      : !ready          ? "等待微信转发目录就绪"
                      : last.Length > 0 ? last
                                        : "等待新的微信转发";
        pause.Text = paused ? "恢复自动收起" : "暂停自动收起";
        tray.Text = "微信转发自动收起 · " + status.Text;
        counters.Write(0, ready ? 1 : 0);
        counters.Write(4, arrivals);
        counters.Write(8, openings);
        counters.Write(12, attempts);
        counters.Write(16, confirmed);
        counters.Write(20, paused ? 1 : 0);
    }
    void SetPaused(bool value)
    {
        paused = value;
        rule.Reset();
        last = "";
        active = checking = IntPtr.Zero;
        if (paused)
        {
            quick.Stop();
            upkeep.Stop();
            Detach();
        }
        else
        {
            EnsureListening();
            upkeep.Start();
        }
        UpdateStatus();
    }
    void Detach()
    {
        if (watcher != null)
        {
            watcher.Dispose();
            watcher = null;
        }
        if (hook != IntPtr.Zero)
        {
            WindowInfo.UnhookWinEvent(hook);
            hook = IntPtr.Zero;
        }
    }
    internal static FileSystemWatcher Listen(string directory, FileSystemEventHandler onNew,
                                             ErrorEventHandler onError)
    {
        var fs = new FileSystemWatcher(directory, "*.zip") { IncludeSubdirectories = false,
                                                             NotifyFilter = NotifyFilters.FileName };
        fs.Created += onNew;
        fs.Renamed += (s, e) => onNew(s, e);
        fs.Error += onError;
        try
        {
            fs.EnableRaisingEvents = true;
            return fs;
        }
        catch
        {
            fs.Dispose();
            throw;
        }
    }
    void EnsureListening()
    {
        if (paused || quitting)
            return;
        try
        {
            var folder = new DirectoryInfo(inbox);
            if (!folder.Exists || (folder.Attributes & FileAttributes.ReparsePoint) != 0)
            {
                if (watcher != null || hook != IntPtr.Zero)
                {
                    Detach();
                    rule.Reset();
                    UpdateStatus();
                }
                return;
            }
            if (watcher != null && bound != folder.CreationTimeUtc)
            {
                Detach();
                rule.Reset();
            }
            if (watcher == null)
            {
                watcher = Listen(inbox,
                                 (s, e) =>
                                 {
                                     if (!string.Equals(Path.GetExtension(e.Name), ".zip",
                                                        StringComparison.OrdinalIgnoreCase))
                                         return;
                                     var now = watch.ElapsedMilliseconds;
                                     Queue(() =>
                                           {
                                               if (watcher == s && !paused && !quitting)
                                                   NewFile(now);
                                           });
                                 },
                                 (s, e) => Queue(() =>
                                                 {
                                                     if (watcher == s)
                                                     {
                                                         Detach();
                                                         rule.Reset();
                                                         UpdateStatus();
                                                     }
                                                 }));
                bound = folder.CreationTimeUtc;
            }
            if (hook == IntPtr.Zero)
            {
                hook = WindowInfo.OnForeground(callback);
                Observe(WindowInfo.GetForegroundWindow());
                UpdateStatus();
            }
        }
        catch (Exception)
        {
            Detach();
            rule.Reset();
            UpdateStatus();
        }
    }
    void ForegroundChanged(IntPtr h, uint ev, IntPtr hwnd, int obj, int child, uint tid, uint ms)
    {
        if (paused || quitting || hwnd == IntPtr.Zero || h != hook)
            return;
        Observe(hwnd);
        if (rule.Current == Front.WorkBuddy && rule.Arrival.HasValue)
            TryMinimize(hwnd);
    }
    void Observe(IntPtr hwnd)
    {
        var who = WindowInfo.Identify(hwnd);
        if (who == Front.WorkBuddy && rule.Current != Front.WorkBuddy && rule.Arrival.HasValue)
            openings++;
        rule.Focus(who, watch.ElapsedMilliseconds);
        active = hwnd;
    }
    void NewFile(long now)
    {
        arrivals++;
        IntPtr hwnd = WindowInfo.GetForegroundWindow();
        if (hwnd != IntPtr.Zero)
            Observe(hwnd);
        rule.NewTransfer(now);
        expiry = now + 8800;
        last = "已检测到新转发";
        TryMinimize(hwnd);
        quick.Start();
        UpdateStatus();
    }
    void Tick()
    {
        var now = watch.ElapsedMilliseconds;
        if (checking != IntPtr.Zero)
        {
            if (WindowInfo.IsIconic(checking))
            {
                confirmed++;
                counters.Write(32, (int)(now - sentAt));
                last = DateTime.Now.ToString("HH:mm:ss") + " 已收起 WorkBuddy";
                checking = IntPtr.Zero;
                UpdateStatus();
            }
            else if (now - sentAt > 1200)
            {
                last = "本次未能确认收起";
                checking = IntPtr.Zero;
                UpdateStatus();
            }
        }
        if (!rule.Arrival.HasValue || now > expiry)
        {
            if (checking == IntPtr.Zero)
                quick.Stop();
            if (rule.Arrival.HasValue)
            {
                rule.Consume();
                last = "窗口未匹配，已跳过";
                UpdateStatus();
            }
            return;
        }
        var h = WindowInfo.GetForegroundWindow();
        if (h == IntPtr.Zero)
            return;
        if (h != active)
            Observe(h);
        TryMinimize(h);
    }
    void TryMinimize(IntPtr h)
    {
        if (h == IntPtr.Zero || checking != IntPtr.Zero || !rule.CanMinimize(watch.ElapsedMilliseconds))
            return;
        if (!WindowInfo.IsWindowVisible(h) || WindowInfo.IsIconic(h) ||
            WindowInfo.Identify(h) != Front.WorkBuddy || WindowInfo.GetForegroundWindow() != h)
            return;
        long now = watch.ElapsedMilliseconds;
        var activation = rule.Activated.Value;
        var receipt = rule.Arrival.Value;
        attempts++;
        rule.Consume();
        if (WindowInfo.Minimize(h))
        {
            checking = h;
            sentAt = now;
        }
        else
            last = "系统未接受收起请求";
        counters.Write(24, (int)(now - Math.Max(activation, receipt)));
        counters.Write(28, (int)(now - activation));
        counters.Write(32, -1);
        UpdateStatus();
    }
    protected override void ExitThreadCore()
    {
        if (!quitting)
        {
            quitting = true;
            quick.Dispose();
            upkeep.Dispose();
            Detach();
            stop.Unregister(null);
            end.Dispose();
            tray.Visible = false;
            tray.Dispose();
            menu.Dispose();
            counters.Dispose();
            map.Dispose();
            dispatch.Dispose();
        }
        base.ExitThreadCore();
    }
    [STAThread]
    internal static int Main(string[] args)
    {
        if (args.Length == 1)
        {
            try
            {
                if (args[0] == "--enable-startup")
                    return Startup.Enable(true) ? 0 : 2;
                if (args[0] == "--disable-startup")
                    return Startup.Enable(false) ? 0 : 2;
                if (args[0] == "--stop")
                {
                    using (var signal = EventWaitHandle.OpenExisting(Key + "End")) signal.Set();
                    return 0;
                }
            }
            catch
            {
                return 2;
            }
            return 1;
        }
        bool first;
        using (var unique = new Mutex(true, Key + "One", out first))
        {
            if (!first)
                return 0;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            using (var guard = new Guard()) Application.Run(guard);
            unique.ReleaseMutex();
        }
        return 0;
    }
}
