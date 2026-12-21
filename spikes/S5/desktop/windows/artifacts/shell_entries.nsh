!macro WdtShellEntriesInstall
  StrCpy $0 "Send with WDT"
  StrCmp $LANGUAGE 1049 0 +2
  StrCpy $0 "Отправить через WDT"
  StrCmp $LANGUAGE 1058 0 +2
  StrCpy $0 "Надіслати через WDT"
  WriteRegStr HKCU "Software\Classes\*\shell\WDTSend" "" "$0"
  WriteRegStr HKCU "Software\Classes\*\shell\WDTSend" "Icon" '"$INSTDIR\wdt-desktop.exe",0'
  WriteRegStr HKCU "Software\Classes\*\shell\WDTSend" "MultiSelectModel" "Player"
  WriteRegStr HKCU "Software\Classes\*\shell\WDTSend\command" "" '"$INSTDIR\wdt-desktop.exe" send -- "%1"'
  WriteRegStr HKCU "Software\Classes\Directory\shell\WDTSend" "" "$0"
  WriteRegStr HKCU "Software\Classes\Directory\shell\WDTSend" "Icon" '"$INSTDIR\wdt-desktop.exe",0'
  WriteRegStr HKCU "Software\Classes\Directory\shell\WDTSend" "MultiSelectModel" "Player"
  WriteRegStr HKCU "Software\Classes\Directory\shell\WDTSend\command" "" '"$INSTDIR\wdt-desktop.exe" send -- "%1"'
  WriteRegStr HKCU "Software\Classes\Directory\Background\shell\WDTSend" "" "$0"
  WriteRegStr HKCU "Software\Classes\Directory\Background\shell\WDTSend" "Icon" '"$INSTDIR\wdt-desktop.exe",0'
  WriteRegStr HKCU "Software\Classes\Directory\Background\shell\WDTSend\command" "" '"$INSTDIR\wdt-desktop.exe" send -- "%V"'
  CreateShortCut "$SENDTO\Wireless Data Transmission.lnk" "$INSTDIR\wdt-desktop.exe" "send --" "$INSTDIR\wdt-desktop.exe" 0
!macroend

!macro WdtShellEntriesUninstall
  DeleteRegKey HKCU "Software\Classes\*\shell\WDTSend"
  DeleteRegKey HKCU "Software\Classes\Directory\shell\WDTSend"
  DeleteRegKey HKCU "Software\Classes\Directory\Background\shell\WDTSend"
  Delete "$SENDTO\Wireless Data Transmission.lnk"
!macroend
