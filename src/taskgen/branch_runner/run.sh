#!/bin/bash
# Runs the hidden behavioral suite against /workspace/executable and always leaves a
# results.xml behind, even when pytest itself cannot start.
set -u
cd "$(dirname "$0")/.."
export LC_ALL=C.UTF-8 LANG=C.UTF-8 TZ=UTC PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
rm -f eval/results.xml

# The submission is extracted into /workspace before this archive, so a candidate can
# plant files under eval/ that pytest would otherwise import (conftest.py hooks,
# modules shadowing the stdlib). Keep only what this branch shipped.
(
  cd eval || exit 0
  find . -type f ! -name MANIFEST | sed 's|^\./||' | LC_ALL=C sort > .have
  LC_ALL=C comm -23 .have MANIFEST | tr '\n' '\0' | xargs -0 -r rm -f
  rm -f .have
)

python3 -P -m pytest -c eval/pytest.ini --rootdir=/workspace --junitxml=eval/results.xml eval/tests
rc=$?

if [ ! -s eval/results.xml ]; then
  printf '%s\n' '<testsuites><testsuite name="eval" tests="1" errors="1"><testcase classname="eval" name="harness"><error message="pytest produced no results.xml"/></testcase></testsuite></testsuites>' > eval/results.xml
  exit 1
fi
exit $rc
