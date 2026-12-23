# fixture-database

A small package whose tests need Postgres. The weekly run of `python-mutation` starts
it from `compose.yaml` with `test_compose_file`. Without that input the tests fail.
