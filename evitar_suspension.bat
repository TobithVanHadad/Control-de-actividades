@echo off
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
echo Listo. En corriente electrica, la computadora no deberia suspenderse.
pause
