# radaway-fallout

Fallout, run as `bin/radaway-fallout PACKAGE_DIR TESTS_DIR [--files FILE ...] [--top N]`.

It weighs each production function: its own lines, every test that reaches it, and the fixtures, helpers, setup methods and fakes those tests use. Tests that reach it only through other code, or through a call that cannot be pinned to one definition, are counted apart as reachable. The weight is how much a change to the function drags along.

It reads the code model from radaway-radengine. Each test framework needs its own front end; pytest, with conftest scoping and autouse fixtures, is the first.
