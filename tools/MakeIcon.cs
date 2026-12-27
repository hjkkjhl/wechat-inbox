using System;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
class Logo
{
    static void Make(int n, string path)
    {
        using (Bitmap image = new Bitmap(n, n, PixelFormat.Format32bppArgb)) using (
            Graphics g = Graphics.FromImage(image))
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.ScaleTransform(n / 100f, n / 100f);
            GraphicsPath shape = new GraphicsPath();
            foreach (int i in new[] { 0, 1, 2, 3 })
                shape.AddArc(i == 1 || i == 2 ? 58 : 1, i >= 2 ? 58 : 1, 41, 41, 180 + 90 * i, 90);
            shape.CloseFigure();
            g.FillPath(new LinearGradientBrush(new Point(0, 0), new Point(100, 100),
                                               Color.FromArgb(7, 160, 138), Color.FromArgb(4, 78, 83)),
                       shape);
            using (var p = new Pen(Color.White, 7))
            {
                p.LineJoin = LineJoin.Round;
                p.StartCap = p.EndCap = LineCap.Round;
                g.DrawLines(
                    p, new[] { new Point(23, 49), new Point(23, 74), new Point(77, 74), new Point(77, 49) });
                g.DrawLine(p, 50, 21, 50, 57);
                g.DrawLines(p, new[] { new Point(36, 43), new Point(50, 57), new Point(64, 43) });
            }
            if (path.EndsWith(".ico"))
            {
                using (var output = File.Create(path)) Icon.FromHandle(image.GetHicon()).Save(output);
            }
            else
                image.Save(path, ImageFormat.Png);
        }
    }
    static void Main()
    {
        Make(64, "inbox.ico");
    }
}
