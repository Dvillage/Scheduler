@echo off
setlocal

REM === PyInstaller 実行 ===
py -m PyInstaller script/main.py --onefile --name Scheduler --icon=setting/scheduler.ico

REM === dist/Scheduler が生成されるまで待つ（念のため） ===
if not exist "dist" (
    echo dist が見つかりません。PyInstaller の出力を確認してください。
    pause
    exit /b 1
)

REM === setting ディレクトリを dist/Scheduler/setting にコピー ===
echo setting ディレクトリをコピー中...
xcopy /E /I /Y "setting" "dist\setting"

echo 完了しました。
pause