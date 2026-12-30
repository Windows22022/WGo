#ifndef MyAppVersion
  #define MyAppVersion "1.7.0"
#endif
#ifndef MyAppVersionDash
  #define MyAppVersionDash "1-7-0"
#endif
#ifndef SourceDir
  #define SourceDir "C:\WGo"
#endif
#ifndef OutDir
  #define OutDir "Output"
#endif

[Setup]
AppId={{8F4A2B1C-9D3E-4F5A-B6C7-1E2D3C4B5A69}
AppName=WGo
AppVersion={#MyAppVersion}
AppVerName=WGo {#MyAppVersion}
AppPublisher=Windows220_22
AppPublisherURL=https://github.com/Windows22022/WGo
AppSupportURL=https://discord.gg/SEv2hWNWet
AppUpdatesURL=https://github.com/Windows22022/WGo/releases/latest
DefaultDirName=C:\WGo
DefaultGroupName=WGo
AllowNoIcons=yes
OutputDir={#OutDir}
OutputBaseFilename=WGo_Setup_v{#MyAppVersionDash}
SetupIconFile={#SourceDir}\bin\icon.ico
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110,110
DisableWelcomePage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=admin
UninstallDisplayIcon={app}\WGo.exe
UninstallDisplayName=WGo - Обход DPI и MTProto прокси
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
SetupWindowTitle=Установка %1
WizardSelectDir=Расположение файлов
SelectDirLabel3=Мастер установит [name] в указанную директорию (рекомендуется путь без кириллицы).
SelectDirBrowseLabel=Нажмите «Далее» для продолжения или выберите другую папку.
WizardSelectTasks=Дополнительные параметры
SelectTasksLabel2=Выберите нужные опции перед началом установки:
WizardReady=Все готово к установке
ReadyLabel1=Мастер готов приступить к установке [name] на ваш компьютер.
ReadyLabel2a=Нажмите «Установить», чтобы начать копирование файлов.
FinishedHeadingLabel=Установка [name] завершена
FinishedLabelNoIcons=Программа [name] успешно установлена и готова к работе.
FinishedLabel=Программа [name] успешно установлена и готова к работе.

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Ярлыки:"

[Files]
Source: "{#SourceDir}\lists\list-exclude.txt"; DestDir: "{app}\lists"; Flags: ignoreversion onlyifdoesntexist
Source: "{#SourceDir}\lists\ipset-exclude.txt"; DestDir: "{app}\lists"; Flags: ignoreversion onlyifdoesntexist
Source: "{#SourceDir}\lists\methods-custom.txt"; DestDir: "{app}\lists"; Flags: ignoreversion onlyifdoesntexist
Source: "{#SourceDir}\lists\methods.txt"; DestDir: "{app}\lists"; Flags: ignoreversion
Source: "{#SourceDir}\lists\list-general.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\lists\list-google.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\lists\list-cf.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\lists\ipset-all.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\lists\list-ping.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\lists\hosts.txt"; DestDir: "{tmp}\wgo_lists"; Flags: ignoreversion deleteafterinstall
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "\lists\*;\unins*;__pycache__\*;*.pyc;*.spec;\build\*;\dist\*;\WGo.py;\best_method.txt;\config.json;\stats.json;\wgo.log"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\WGo"; Filename: "{app}\WGo.exe"
Name: "{group}\Удалить WGo"; Filename: "{uninstallexe}"
Name: "{autodesktop}\WGo"; Filename: "{app}\WGo.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\WGo.exe"; Description: "Запустить WGo сейчас"; Flags: nowait postinstall skipifsilent

[Code]
var
  ActionPage: TWizardPage;
  UpdateRadio: TNewRadioButton;
  CleanInstallRadio: TNewRadioButton;
  UninstallRadio: TNewRadioButton;
  ExistingUninstallExe: String;
  ExistingInstallDir: String;
  ResetConfigOnInstall: Boolean;
  FooterLabel: TNewStaticText;

function HasNonAscii(const S: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to Length(S) do
  begin
    if Ord(S[I]) > 127 then
    begin
      Result := True;
      Exit;
    end;
  end;
end;

function GetUninstallInfo(var UninstExe, InstallDir: String): Boolean;
var
  sUnInstPath: String;
begin
  sUnInstPath := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{8F4A2B1C-9D3E-4F5A-B6C7-1E2D3C4B5A69}_is1';
  UninstExe := '';
  InstallDir := '';
  if not RegQueryStringValue(HKLM, sUnInstPath, 'UninstallString', UninstExe) then
    RegQueryStringValue(HKCU, sUnInstPath, 'UninstallString', UninstExe);
  if not RegQueryStringValue(HKLM, sUnInstPath, 'InstallLocation', InstallDir) then
    RegQueryStringValue(HKCU, sUnInstPath, 'InstallLocation', InstallDir);
  UninstExe := RemoveQuotes(UninstExe);
  InstallDir := RemoveBackslashUnlessRoot(RemoveQuotes(InstallDir));
  Result := (UninstExe <> '') and FileExists(UninstExe);
end;

procedure StopRunningServices();
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/F /T /IM WGo.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM winws.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'stop WinDivert', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'delete WinDivert', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'stop WinDivert14', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'delete WinDivert14', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'stop monkey', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'delete monkey', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(450);
end;

procedure CleanWGoHosts();
var
  HostsFile: String;
  Lines, OutLines: TArrayOfString;
  I, OutLen, ResultCode: Integer;
  InBlock, Changed: Boolean;
  Trimmed: String;
begin
  HostsFile := ExpandConstant('{sys}\drivers\etc\hosts');
  if not FileExists(HostsFile) then
    Exit;
  if not LoadStringsFromFile(HostsFile, Lines) then
    Exit;
  InBlock := False;
  Changed := False;
  OutLen := 0;
  SetArrayLength(OutLines, GetArrayLength(Lines));
  for I := 0 to GetArrayLength(Lines) - 1 do
  begin
    Trimmed := Trim(Lines[I]);
    if Trimmed = '# --- WGo START ---' then
    begin
      InBlock := True;
      Changed := True;
      Continue;
    end;
    if InBlock then
    begin
      if Trimmed = '# --- WGo END ---' then
        InBlock := False;
      Continue;
    end;
    OutLines[OutLen] := Lines[I];
    OutLen := OutLen + 1;
  end;
  if Changed then
  begin
    SetArrayLength(OutLines, OutLen);
    SaveStringsToUTF8File(HostsFile, OutLines, False);
    Exec('ipconfig.exe', '/flushdns', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
end;

procedure MergeListFile(const FileName: String);
var
  SrcFile, DstFile: String;
  SrcLines, DstLines, OutLines: TArrayOfString;
  I, J, OutLen: Integer;
  Trimmed: String;
  Found: Boolean;
begin
  SrcFile := ExpandConstant('{tmp}\wgo_lists\') + FileName;
  DstFile := ExpandConstant('{app}\lists\') + FileName;
  if not FileExists(SrcFile) then
    Exit;
  ForceDirectories(ExpandConstant('{app}\lists'));
  if ResetConfigOnInstall or (not FileExists(DstFile)) then
  begin
    CopyFile(SrcFile, DstFile, False);
    Exit;
  end;
  if not LoadStringsFromFile(SrcFile, SrcLines) then
    Exit;
  if not LoadStringsFromFile(DstFile, DstLines) then
  begin
    CopyFile(SrcFile, DstFile, False);
    Exit;
  end;

  OutLen := GetArrayLength(DstLines);
  SetArrayLength(OutLines, OutLen + GetArrayLength(SrcLines));
  for I := 0 to OutLen - 1 do
    OutLines[I] := DstLines[I];

  for I := 0 to GetArrayLength(SrcLines) - 1 do
  begin
    Trimmed := Trim(SrcLines[I]);
    if (Trimmed = '') or (Copy(Trimmed, 1, 1) = '#') then
      Continue;
    Found := False;
    for J := 0 to OutLen - 1 do
    begin
      if CompareText(Trim(OutLines[J]), Trimmed) = 0 then
      begin
        Found := True;
        Break;
      end;
    end;
    if not Found then
    begin
      OutLines[OutLen] := Trimmed;
      OutLen := OutLen + 1;
    end;
  end;

  if OutLen > GetArrayLength(DstLines) then
  begin
    SetArrayLength(OutLines, OutLen);
    SaveStringsToUTF8File(DstFile, OutLines, False);
  end;
end;

procedure FooterClick(Sender: TObject);
var
  ErrorCode: Integer;
begin
  ShellExec('open', 'https://discord.gg/SEv2hWNWet', '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode);
end;

function CreateOptionBlock(Page: TWizardPage; TopPos: Integer; TitleText, DescText: String; CheckedDefault: Boolean): TNewRadioButton;
var
  DescLbl: TNewStaticText;
begin
  Result := TNewRadioButton.Create(Page);
  Result.Parent := Page.Surface;
  Result.Caption := TitleText;
  Result.Left := 4;
  Result.Top := TopPos;
  Result.Width := Page.SurfaceWidth - 8;
  Result.Font.Style := [fsBold];
  Result.Font.Size := 10;
  Result.Checked := CheckedDefault;

  DescLbl := TNewStaticText.Create(Page);
  DescLbl.Parent := Page.Surface;
  DescLbl.Caption := DescText;
  DescLbl.Left := 22;
  DescLbl.Top := TopPos + 22;
  DescLbl.Width := Page.SurfaceWidth - 26;
  DescLbl.WordWrap := True;
  DescLbl.Font.Color := clGrayText;
  DescLbl.Font.Size := 9;
end;

procedure InitializeWizard();
begin
  ResetConfigOnInstall := False;

  WizardForm.PageNameLabel.Font.Size := 11;
  WizardForm.PageNameLabel.Font.Style := [fsBold];

  FooterLabel := TNewStaticText.Create(WizardForm);
  FooterLabel.Parent := WizardForm;
  FooterLabel.Caption := 'WGo v{#MyAppVersion} • Discord сообщество';
  FooterLabel.Left := 20;
  FooterLabel.Top := WizardForm.NextButton.Top + 6;
  FooterLabel.Font.Color := clGrayText;
  FooterLabel.Cursor := crHand;
  FooterLabel.OnClick := @FooterClick;

  if GetUninstallInfo(ExistingUninstallExe, ExistingInstallDir) then
  begin
    if ExistingInstallDir <> '' then
      WizardForm.DirEdit.Text := ExistingInstallDir;

    ActionPage := CreateCustomPage(
      wpSelectDir,
      'Управление установкой WGo',
      'На вашем компьютере уже обнаружена установленная копия программы.'
    );

    UpdateRadio := CreateOptionBlock(
      ActionPage,
      12,
      'Обновить или переустановить WGo',
      'Обновит программу, методы и списки обхода. Ваши исключения, правки и настройки сохранятся.',
      True
    );

    CleanInstallRadio := CreateOptionBlock(
      ActionPage,
      78,
      'Чистая переустановка со сбросом',
      'Полностью перезапишет файлы программы и сбросит текущие настройки к заводским.',
      False
    );

    UninstallRadio := CreateOptionBlock(
      ActionPage,
      144,
      'Удалить WGo с компьютера',
      'Остановит сетевые службы, очистит hosts, удалит файлы программы и автозагрузку.',
      False
    );
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if Assigned(ActionPage) and (PageID = wpSelectDir) then
    Result := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    if HasNonAscii(WizardForm.DirEdit.Text) then
    begin
      if MsgBox(
        'Выбранный путь содержит кириллицу или спецсимволы. Для стабильной работы драйвера WinDivert рекомендуется путь на латинице (например, C:\WGo).' + #13#10#13#10 + 'Все равно продолжить установку сюда?',
        mbConfirmation, MB_YESNO
      ) = IDNO then
      begin
        Result := False;
        Exit;
      end;
    end;
  end;

  if Assigned(ActionPage) and (CurPageID = ActionPage.ID) then
  begin
    if UninstallRadio.Checked then
    begin
      StopRunningServices();
      CleanWGoHosts();
      Exec(ExistingUninstallExe, '/SILENT', '', SW_SHOW, ewWaitUntilTerminated, ResultCode);
      MsgBox('WGo был успешно удален с вашего компьютера.', mbInformation, MB_OK);
      Abort;
    end;
    ResetConfigOnInstall := CleanInstallRadio.Checked;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssInstall then
  begin
    StopRunningServices();
    if ResetConfigOnInstall then
    begin
      CleanWGoHosts();
      DelTree(ExpandConstant('{localappdata}\WGo'), True, True, True);
      DelTree(ExpandConstant('{app}\lists'), True, True, True);
      Exec('schtasks.exe', '/delete /tn "WGo" /f', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    end;
  end;
  if CurStep = ssPostInstall then
  begin
    MergeListFile('list-general.txt');
    MergeListFile('list-google.txt');
    MergeListFile('list-cf.txt');
    MergeListFile('ipset-all.txt');
    MergeListFile('list-ping.txt');
    MergeListFile('hosts.txt');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    StopRunningServices();
    CleanWGoHosts();
    Exec('schtasks.exe', '/delete /tn "WGo" /f', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('schtasks.exe', '/delete /tn "WGo_Restart_Task" /f', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    if MsgBox('Удалить сохраненные настройки и статистику WGo?', mbConfirmation, MB_YESNO) = IDYES then
    begin
      DelTree(ExpandConstant('{localappdata}\WGo'), True, True, True);
    end;
  end;
end;
