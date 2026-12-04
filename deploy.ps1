$files = Get-ChildItem -Path . -File | Where-Object { $_.Extension -in ".py", ".sh" } | ForEach-Object { $_.Name }
scp @files pitv:~/tv-dashboard/
ssh pitv "sed -i 's/\r$//' ~/tv-dashboard/*.sh && chmod +x ~/tv-dashboard/*.sh && python3 -m py_compile ~/tv-dashboard/*.py && setsid -f ~/tv-dashboard/start_tv.sh </dev/null > /tmp/tv_ui.log 2>&1"
