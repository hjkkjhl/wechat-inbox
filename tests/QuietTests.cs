using System;
using System.IO;
using System.Threading;
using System.Diagnostics;
using System.Collections.Concurrent;
using System.Windows.Forms;
using System.Drawing;

class Verify
{
    static int checks;
    static void Ok(bool ok, string label)
    {
        if (!ok)
            throw new Exception(label);
        Console.WriteLine("OK " + (++checks) + " " + label);
    }
    static void Decision()
    {
        var r = new Rule();
        r.Focus(Front.Weixin, 0);
        r.Focus(Front.WorkBuddy, 100);
        Ok(!r.CanMinimize(300), "manual WorkBuddy without a transfer");
        r.NewTransfer(340);
        Ok(r.CanMinimize(341), "window first, then new ZIP");
        r.Consume();
        Ok(!r.CanMinimize(400), "once per event");
        r.Reset();
        r.NewTransfer(100);
        r.Focus(Front.WorkBuddy, 220);
        Ok(!r.CanMinimize(400), "no Weixin handoff, other apps protected");
        r.Reset();
        r.Focus(Front.Weixin, 100);
        r.NewTransfer(120);
        r.Focus(Front.WorkBuddy, 200);
        Ok(r.CanMinimize(200), "ZIP first, instant match when WorkBuddy opens");
        r.Focus(Front.Other, 302);
        r.Focus(Front.WorkBuddy, 400);
        Ok(!r.CanMinimize(600), "user switched away before action");
        r.Reset();
        r.Focus(Front.Weixin, 20);
        r.Focus(Front.WorkBuddy, 100);
        r.NewTransfer(3400);
        Ok(!r.CanMinimize(3580), "already working in WorkBuddy");
        r.Reset();
        r.Focus(Front.Weixin, 10);
        r.Focus(Front.Receiver, 60);
        r.NewTransfer(100);
        r.Focus(Front.WorkBuddy, 560);
        Ok(r.CanMinimize(670), "via the registered share target");
        r.Reset();
        Ok(!r.CanMinimize(900), "pause clears pending action");
        r.Focus(Front.Weixin, 10);
        r.NewTransfer(30);
        r.Focus(Front.Other, 50);
        r.Focus(Front.WorkBuddy, 7000);
        Ok(!r.CanMinimize(7120), "old context expires");
        r.Reset();
        r.Focus(Front.Weixin, 20);
        r.NewTransfer(100);
        r.Focus(Front.WorkBuddy, 9700);
        Ok(!r.CanMinimize(9850), "old package expires");
    }
    static void Watch()
    {
        string root =
            Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        string old = Path.Combine(root, "old.zip"), other = Path.Combine(root, "partial.tmp");
        string one = Path.Combine(root, "one.zip"), two = Path.Combine(root, "two.zip");
        try
        {
            File.WriteAllText(old, "old");
            var hits = new ConcurrentQueue<string>();
            using (var signal = new AutoResetEvent(false)) using (
                var listener = Guard.Listen(root,
                                            (o, e) =>
                                            {
                                                hits.Enqueue(e.Name);
                                                signal.Set();
                                            },
                                            (o, e) => hits.Enqueue("error")))
            {
                File.AppendAllText(old, "append");
                File.WriteAllText(other, "test");
                Ok(!signal.WaitOne(250), "old ZIP, edits and temporary files ignored");
                File.WriteAllText(one, "test");
                string name;
                Ok(signal.WaitOne(2400) && hits.TryDequeue(out name) && name == "one.zip",
                   "new archive detected");
                File.Move(other, two);
                Ok(signal.WaitOne(2400) && hits.TryDequeue(out name) && name == "two.zip",
                   "atomic rename detected");
            }
        }
        finally
        {
            foreach (var path in new[] { old, other, one, two })
                if (File.Exists(path))
                    File.Delete(path);
            Directory.Delete(root);
        }
    }
    sealed class TestWindow : Form
    {
        protected override bool ShowWithoutActivation
        {
            get {
                return true;
            }
        }
    }
    static void Ui()
    {
        var pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        var actual = Path.Combine(pf, @"WorkBuddy\versions\5.13.2\WorkBuddy-app.exe");
        Ok(WindowInfo.Kind(actual, "Chrome_WidgetWin_1", true) == Front.WorkBuddy,
           "local versioned executable");
        Ok(WindowInfo.Kind(actual, "Chrome_WidgetWin_1", false) == Front.Other &&
               WindowInfo.Kind(actual, "#32770", true) == Front.Other,
           "child and dialog excluded");
        Ok(WindowInfo.Kind(@"C:\other\WorkBuddy-app.exe", "Chrome_WidgetWin_1", true) == Front.Other,
           "unrelated path excluded");
        using (var f = new TestWindow { ShowInTaskbar = false, Opacity = 0, Size = new Size(200, 130),
                                        StartPosition = FormStartPosition.Manual,
                                        Location = new Point(-18000, -18000) })
        {
            f.Show();
            Application.DoEvents();
            Ok(WindowInfo.Identify(f.Handle) == Front.Other, "unrelated window protected");
            Ok(!WindowInfo.IsIconic(f.Handle) && WindowInfo.Minimize(f.Handle),
               "move behind and minimize isolated invisible test window only");
            var timer = Stopwatch.StartNew();
            while (!WindowInfo.IsIconic(f.Handle) && timer.ElapsedMilliseconds < 1000)
            {
                Application.DoEvents();
                Thread.Sleep(10);
            }
            Ok(WindowInfo.IsIconic(f.Handle), "Windows confirmed minimize");
            f.Close();
        }
    }
    [STAThread]
    static int Main()
    {
        try
        {
            Decision();
            Watch();
            Ui();
            Console.WriteLine("PASS " + checks);
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(ex);
            return 1;
        }
    }
}
