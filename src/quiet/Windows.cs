using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;

internal static class WindowInfo
{
    internal delegate void OnFocus(IntPtr hook, uint id, IntPtr hwnd, int obj, int child, uint tid, uint ms);
    [DllImport("user32.dll")]
    internal static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")]
    internal static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")]
    internal static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")]
    static extern bool ShowWindowAsync(IntPtr h, int show);
    [DllImport("user32.dll")]
    static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int width, int height, uint flags);
    internal static bool Minimize(IntPtr h)
    {
        // Send only the matched window behind the user's work before the minimize animation.
        // Preserve topmost mode, position and dimensions. Never hide, close, or change OS settings.
        const uint noSize = 1, noMove = 2, noActivate = 16, noOwnerZ = 0x200, asyncPos = 0x4000;
        if ((GetWindowLong(h, -20) & 8) == 0)
            SetWindowPos(h, new IntPtr(1), 0, 0, 0, 0, noSize | noMove | noActivate | noOwnerZ | asyncPos);
        return ShowWindowAsync(h, 6);
    }
    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern int GetClassName(IntPtr h, StringBuilder name, int count);
    [DllImport("user32.dll")]
    static extern IntPtr GetWindow(IntPtr h, uint command);
    [DllImport("user32.dll", EntryPoint = "GetWindowLongW")]
    static extern int GetWindowLong(IntPtr h, int field);
    [DllImport("user32.dll")]
    static extern IntPtr SetWinEventHook(uint min, uint max, IntPtr module, OnFocus callback, uint pid,
                                         uint tid, uint flags);
    [DllImport("user32.dll")]
    internal static extern bool UnhookWinEvent(IntPtr hook);
    [DllImport("kernel32.dll")]
    static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll")]
    static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern bool QueryFullProcessImageName(IntPtr handle, uint flags, StringBuilder path, ref int len);
    // One foreground-change notification only. WINEVENT_OUTOFCONTEXT, no injected code.
    internal static IntPtr OnForeground(OnFocus f)
    {
        return SetWinEventHook(3, 3, IntPtr.Zero, f, 0, 0, 2);
    }

    static readonly string PF = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
    static readonly string WX = Path.Combine(PF, @"Tencent\Weixin\Weixin.exe");
    static readonly string Buddy = Path.Combine(PF, "WorkBuddy");
    static readonly string VersionRoot = Path.Combine(Buddy, "versions");
    static bool Same(string a, string b)
    {
        return string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
    }
    internal static Front Kind(string exe, string cls, bool isMain)
    {
        if (Same(exe, WX))
            return Front.Weixin;
        if (Same(exe, Path.Combine(Buddy, @"share-target\WorkBuddyShareTarget.exe")))
            return Front.Receiver;
        if (!isMain || cls != "Chrome_WidgetWin_1")
            return Front.Other;
        if (Same(exe, Path.Combine(Buddy, "WorkBuddy.exe")))
            return Front.WorkBuddy;
        if (Same(Path.GetFileName(exe), "WorkBuddy-app.exe") &&
            Same(Path.GetDirectoryName(Path.GetDirectoryName(exe)), VersionRoot))
            return Front.WorkBuddy;
        return Front.Other;
    }
    internal static Front Identify(IntPtr h)
    {
        if (h == IntPtr.Zero)
            return Front.Other;
        var cls = new StringBuilder(128);
        if (GetClassName(h, cls, cls.Capacity) == 0)
            return Front.Other;
        string kind = cls.ToString();
        if (!kind.StartsWith("Qt", StringComparison.Ordinal) && kind != "Chrome_WidgetWin_1" &&
            !kind.StartsWith("WindowsForms", StringComparison.Ordinal))
            return Front.Other;
        uint pid;
        if (GetWindowThreadProcessId(h, out pid) == 0)
            return Front.Other;
        var proc = OpenProcess(0x1000, false, pid);
        if (proc == IntPtr.Zero)
            return Front.Other;
        try
        {
            int size = 1024;
            var exe = new StringBuilder(size);
            if (!QueryFullProcessImageName(proc, 0, exe, ref size))
                return Front.Other;
            bool main = GetWindow(h, 4) == IntPtr.Zero && (GetWindowLong(h, -16) & 0x20000) != 0 &&
                        (GetWindowLong(h, -20) & 0x80) == 0;
            return Kind(exe.ToString(), kind, main);
        }
        finally
        {
            CloseHandle(proc);
        }
    }
}
