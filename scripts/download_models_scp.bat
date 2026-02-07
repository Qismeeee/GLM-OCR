@echo off
REM =========================================================================
REM Download deepdoc_vietocr model files from EC2 via SCP.
REM
REM Usage:  scripts\download_models_scp.bat
REM =========================================================================

setlocal

set SSH_KEY=C:\Users\LOQ\Downloads\GLMO.pem
set SCP_HOST=ec2-user@13.213.34.170
set REMOTE_ONNX=/home/ec2-user/deepdoc_vietocr/onnx
set REMOTE_VIETOCR=/home/ec2-user/deepdoc_vietocr/vietocr/weight/vgg_seq2seq.pth

set LOCAL_ONNX=%~dp0..\engines\deepdoc_vietocr\onnx
set LOCAL_VIETOCR=%~dp0..\engines\deepdoc_vietocr\vietocr\weight

REM --- Create target directories -------------------------------------------
if not exist "%LOCAL_ONNX%" mkdir "%LOCAL_ONNX%"
if not exist "%LOCAL_VIETOCR%" mkdir "%LOCAL_VIETOCR%"

REM --- Verify SSH key exists -----------------------------------------------
if not exist "%SSH_KEY%" (
    echo ERROR: SSH key not found at %SSH_KEY%
    exit /b 1
)

echo =========================================================================
echo  Downloading ONNX models from %SCP_HOST%
echo =========================================================================

scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/det.onnx"            "%LOCAL_ONNX%\det.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/rec.onnx"            "%LOCAL_ONNX%\rec.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/layout.onnx"         "%LOCAL_ONNX%\layout.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/layout.paper.onnx"   "%LOCAL_ONNX%\layout.paper.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/layout.manual.onnx"  "%LOCAL_ONNX%\layout.manual.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/layout.laws.onnx"    "%LOCAL_ONNX%\layout.laws.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/tsr.onnx"            "%LOCAL_ONNX%\tsr.onnx"
scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_ONNX%/ocr.res"             "%LOCAL_ONNX%\ocr.res"

echo.
echo =========================================================================
echo  Downloading VietOCR weight from %SCP_HOST%
echo =========================================================================

scp -o StrictHostKeyChecking=no -i "%SSH_KEY%" "%SCP_HOST%:%REMOTE_VIETOCR%" "%LOCAL_VIETOCR%\vgg_seq2seq.pth"

echo.
echo =========================================================================
echo  Done.  Verifying files ...
echo =========================================================================

set OK=1

for %%F in (det.onnx rec.onnx layout.onnx layout.paper.onnx layout.manual.onnx layout.laws.onnx tsr.onnx ocr.res) do (
    if exist "%LOCAL_ONNX%\%%F" (
        echo   [OK]   onnx\%%F
    ) else (
        echo   [MISS] onnx\%%F
        set OK=0
    )
)

if exist "%LOCAL_VIETOCR%\vgg_seq2seq.pth" (
    echo   [OK]   vietocr\weight\vgg_seq2seq.pth
) else (
    echo   [MISS] vietocr\weight\vgg_seq2seq.pth
    set OK=0
)

echo.
if "%OK%"=="1" (
    echo All model files downloaded successfully.
) else (
    echo WARNING: Some files are missing. Check the output above.
)

endlocal
