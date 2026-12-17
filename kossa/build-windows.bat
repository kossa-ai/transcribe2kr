@echo off
rem (kossa) Windows + NVIDIA build. Output: dist\transcribe2kr-win-cuda12.zip
rem ASCII only in this file - cmd reads .bat in the console code page. See kossa\README.md.
rem
rem Needs (install once):
rem   - Visual Studio 2022 Build Tools, C++ desktop workload
rem   - CUDA Toolkit 12.x (must be 12: the app ships cublas64_12)
rem   - cmake, ninja (pip install cmake ninja)
rem
rem The source path and TEMP must be ASCII: nvcc fails on non-ASCII paths.

setlocal
set ROOT=%~dp0..
pushd "%ROOT%"
set ROOT=%CD%

if not defined CUDA_PATH set "CUDA_PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.9"
if not exist "%CUDA_PATH%\bin\nvcc.exe" (
  echo nvcc not found: %CUDA_PATH%
  exit /b 1
)
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
if errorlevel 1 (
  echo vcvars64.bat failed - install VS 2022 Build Tools C++
  exit /b 1
)

if not exist "%ROOT%\tmp" mkdir "%ROOT%\tmp"
set TEMP=%ROOT%\tmp
set TMP=%ROOT%\tmp

rem zlib: used by the loop guard. Not present on Windows.
if not exist "%ROOT%\build-zlib\inst\lib" (
  git clone -q --depth 1 -b v1.3.1 https://github.com/madler/zlib "%ROOT%\build-zlib\src" || exit /b 1
  cmake -S "%ROOT%\build-zlib\src" -B "%ROOT%\build-zlib\obj" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="%ROOT%\build-zlib\inst" || exit /b 1
  cmake --build "%ROOT%\build-zlib\obj" --target install || exit /b 1
)

rem 61=GTX 10, 75=GTX 16/RTX 20, 86=RTX 30, 89=RTX 40, 120=RTX 50
cmake -S . -B build-cuda -G Ninja -DCMAKE_BUILD_TYPE=Release ^
  -DT2_BUILD_TESTS=OFF -DT2_MINIAUDIO=OFF ^
  -DZLIB_ROOT="%ROOT%\build-zlib\inst" -DZLIB_USE_STATIC_LIBS=ON ^
  -DGGML_CUDA=ON "-DCMAKE_CUDA_ARCHITECTURES=61;75;86;89;120" ^
  -DCMAKE_CUDA_COMPILER="%CUDA_PATH%\bin\nvcc.exe" || exit /b 1
cmake --build build-cuda --target transcribe2-cli || exit /b 1

rem Package: exe + cudart (redistributable) + licenses.
rem cublas64_12 / cublasLt64_12 are NOT included: the app GPU accel download provides them.
if exist dist rmdir /s /q dist
mkdir dist\transcribe2kr
copy /y build-cuda\bin\transcribe2-cli.exe dist\transcribe2kr\ >nul
copy /y "%CUDA_PATH%\bin\cudart64_12.dll" dist\transcribe2kr\ >nul
copy /y LICENSE dist\transcribe2kr\ >nul
copy /y NOTICE dist\transcribe2kr\ >nul
copy /y THIRD_PARTY_NOTICES.md dist\transcribe2kr\ >nul
for /f %%h in ('git rev-parse --short HEAD') do echo %%h> dist\transcribe2kr\COMMIT.txt
powershell -NoProfile -Command "Compress-Archive -Path dist\transcribe2kr\* -DestinationPath dist\transcribe2kr-win-cuda12.zip -CompressionLevel Optimal" || exit /b 1
powershell -NoProfile -Command "(Get-FileHash dist\transcribe2kr-win-cuda12.zip -Algorithm SHA256).Hash.ToLower()"
popd
