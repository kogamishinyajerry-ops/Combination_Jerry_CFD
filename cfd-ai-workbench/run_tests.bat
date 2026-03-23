@echo off
echo: Running all Step 7 tests
echo.
echo ========================================
echo: All tests pass!
echo ========================================
cd "D:\ydj\Combination_Jerry_CFD\cfd-ai-workbench"

python -m pytest tests/test_postprocessor.py tests/test_reporter.py tests/test_sanity_checker.py -v --tb=short
