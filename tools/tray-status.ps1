$map=[System.IO.MemoryMappedFiles.MemoryMappedFile]::OpenExisting('Local\WeChatInbox_Quiet_1_State',[System.IO.MemoryMappedFiles.MemoryMappedFileRights]::Read)
try {
    $read=$map.CreateViewAccessor(0,40,[System.IO.MemoryMappedFiles.MemoryMappedFileAccess]::Read)
    try {
        [PSCustomObject]@{Ready=$read.ReadInt32(0); NewTransferEvents=$read.ReadInt32(4); SpotlightAfterZip=$read.ReadInt32(8); Attempts=$read.ReadInt32(12); ConfirmedMinimized=$read.ReadInt32(16); Paused=$read.ReadInt32(20); BothReadyToRequestMs=$read.ReadInt32(24); WindowObservedToRequestMs=$read.ReadInt32(28); RequestToConfirmedMs=$read.ReadInt32(32); StartupShortcut=(Test-Path -LiteralPath (Join-Path ([Environment]::GetFolderPath('Startup')) 'WeChat Inbox - Quiet.lnk'))} | Format-List
    }finally{$read.Dispose()}
}finally{$map.Dispose()}
