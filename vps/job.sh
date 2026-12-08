echo RUNNER_WORKS
tail -6 /opt/wsdm/build.log
ls -la /opt/wsdm
cd "$(cat /opt/makefun/kitdir)" && ls && node cli/makefun.mjs --help 2>&1 | head -60
