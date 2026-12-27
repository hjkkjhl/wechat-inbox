using System;

// All timestamps below are monotonic milliseconds. No titles, filenames or document data.
internal enum Front
{
    Other,
    Weixin,
    Receiver,
    WorkBuddy
}

internal sealed class Rule
{
    internal Front Current { get; private set; }
    internal long? Arrival { get; private set; }
    long? exitFromChat, activation;
    internal long? Activated
    {
        get {
            return activation;
        }
    }

    internal void Reset()
    {
        Current = Front.Other;
        Arrival = activation = exitFromChat = null;
    }
    internal void Focus(Front next, long now)
    {
        if (Current == next)
            return;
        if (Current == Front.WorkBuddy)
        {
            // A dismissed or manually switched window may not be minimized on return.
            activation = exitFromChat = Arrival = null;
        }
        if (Current == Front.Weixin || Current == Front.Receiver)
            exitFromChat = now;
        if (next == Front.WorkBuddy)
        {
            if (exitFromChat.HasValue && now - exitFromChat.Value <= 4500)
                activation = now;
            exitFromChat = null;
        }
        Current = next;
    }
    internal void NewTransfer(long now)
    {
        Arrival = now;
    }

    internal bool CanMinimize(long now)
    {
        // Either the window or the ZIP may arrive first. A window already being used is left alone.
        return Current == Front.WorkBuddy && activation.HasValue && Arrival.HasValue &&
               now - activation.Value >= 0 && now - activation.Value <= 2600 && now - Arrival.Value >= 0 &&
               now - Arrival.Value <= 8500;
    }
    internal void Consume()
    {
        activation = exitFromChat = Arrival = null;
    }
}
