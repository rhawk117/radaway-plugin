# Hidden coupling study

Headline: hidden partners fails, supported by 0 of 7 packages.

## Verdicts

| Formula | Verdict | Supporting packages | Combined score | Combined lead |
| --- | --- | --- | --- | --- |
| hidden partners | fails | 0 of 7 | 0.001 (-0.057 to 0.060) | -0.062 (-0.143 to 0.019) |
| hidden strength | fails | 0 of 7 | -0.019 (-0.075 to 0.037) | -0.082 (-0.162 to -0.003) |
| hidden share | fails | 0 of 7 | -0.070 (-0.124 to -0.015) | -0.133 (-0.211 to -0.055) |
| unreachable partners | cannot be told | 0 of 7 | 0.071 (0.012 to 0.131) | 0.008 (-0.073 to 0.089) |

Ranges are 95% ranges of the average over the packages.

## Formulas by package

Every score here is adjusted for code lines and past commits.

| Formula | Package | Score | Pack score | Lead | Churn score | Pack churn score | Supports |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hidden partners | celery | 0.071 | 0.109 | -0.038 | 0.075 | 0.100 | no |
| hidden partners | pylint | -0.059 | -0.004 | -0.055 | 0.065 | 0.060 | no |
| hidden partners | scrapy | 0.019 | -0.051 | 0.069 | 0.090 | 0.077 | no |
| hidden partners | sphinx | 0.041 | 0.058 | -0.017 | -0.098 | -0.116 | no |
| hidden partners | mitmproxy | -0.115 | 0.123 | -0.238 | -0.306 | 0.171 | no |
| hidden partners | matplotlib | 0.048 | 0.197 | -0.149 | -0.022 | 0.199 | no |
| hidden partners | sqlalchemy | 0.004 | 0.012 | -0.007 | 0.125 | 0.016 | no |
| hidden strength | celery | 0.059 | 0.109 | -0.049 | 0.047 | 0.100 | no |
| hidden strength | pylint | -0.065 | -0.004 | -0.062 | 0.009 | 0.060 | no |
| hidden strength | scrapy | 0.004 | -0.051 | 0.054 | 0.099 | 0.077 | no |
| hidden strength | sphinx | 0.007 | 0.058 | -0.051 | -0.129 | -0.116 | no |
| hidden strength | mitmproxy | -0.179 | 0.123 | -0.301 | -0.337 | 0.171 | no |
| hidden strength | matplotlib | 0.064 | 0.197 | -0.134 | -0.107 | 0.199 | no |
| hidden strength | sqlalchemy | -0.021 | 0.012 | -0.033 | 0.133 | 0.016 | no |
| hidden share | celery | -0.052 | 0.109 | -0.160 | -0.053 | 0.100 | no |
| hidden share | pylint | -0.063 | -0.004 | -0.059 | 0.034 | 0.060 | no |
| hidden share | scrapy | -0.058 | -0.051 | -0.007 | -0.014 | 0.077 | no |
| hidden share | sphinx | 0.037 | 0.058 | -0.021 | -0.094 | -0.116 | no |
| hidden share | mitmproxy | -0.101 | 0.123 | -0.224 | -0.353 | 0.171 | no |
| hidden share | matplotlib | -0.145 | 0.197 | -0.342 | -0.185 | 0.199 | no |
| hidden share | sqlalchemy | -0.108 | 0.012 | -0.120 | 0.100 | 0.016 | no |
| unreachable partners | celery | 0.138 | 0.109 | 0.029 | 0.103 | 0.100 | no |
| unreachable partners | pylint | -0.018 | -0.004 | -0.014 | 0.191 | 0.060 | no |
| unreachable partners | scrapy | 0.037 | -0.051 | 0.088 | -0.087 | 0.077 | no |
| unreachable partners | sphinx | 0.088 | 0.058 | 0.030 | -0.181 | -0.116 | no |
| unreachable partners | mitmproxy | 0.025 | 0.123 | -0.098 | -0.197 | 0.171 | no |
| unreachable partners | matplotlib | 0.217 | 0.197 | 0.020 | 0.004 | 0.199 | no |
| unreachable partners | sqlalchemy | 0.010 | 0.012 | -0.001 | 0.206 | 0.016 | no |

## Correlations

Code lines and past commits have no adjusted score because they are what is removed. A missing score prints as no score.

| Package | Measure | Files | Fixes plain | Fixes adjusted | Churn plain | Churn adjusted |
| --- | --- | --- | --- | --- | --- | --- |
| celery | hidden partners | 151 | 0.417 | 0.071 | 0.502 | 0.075 |
| celery | hidden strength | 151 | 0.314 | 0.059 | 0.370 | 0.047 |
| celery | hidden share | 151 | 0.184 | -0.052 | 0.239 | -0.053 |
| celery | unreachable partners | 151 | 0.365 | 0.138 | 0.399 | 0.103 |
| celery | code lines | 151 | 0.583 | no score | 0.650 | no score |
| celery | past commits | 151 | 0.442 | no score | 0.540 | no score |
| celery | pack weight | 151 | 0.548 | 0.109 | 0.598 | 0.100 |
| celery | visible partners | 151 | 0.420 | 0.062 | 0.512 | 0.096 |
| pylint | hidden partners | 170 | 0.286 | -0.059 | 0.394 | 0.065 |
| pylint | hidden strength | 170 | 0.242 | -0.065 | 0.334 | 0.009 |
| pylint | hidden share | 170 | 0.215 | -0.063 | 0.316 | 0.034 |
| pylint | unreachable partners | 170 | 0.226 | -0.018 | 0.382 | 0.191 |
| pylint | code lines | 170 | 0.591 | no score | 0.743 | no score |
| pylint | past commits | 170 | 0.385 | no score | 0.447 | no score |
| pylint | pack weight | 170 | 0.506 | -0.004 | 0.658 | 0.060 |
| pylint | visible partners | 170 | 0.248 | -0.093 | 0.338 | -0.027 |
| scrapy | hidden partners | 161 | 0.270 | 0.019 | 0.391 | 0.090 |
| scrapy | hidden strength | 161 | 0.123 | 0.004 | 0.219 | 0.099 |
| scrapy | hidden share | 161 | 0.048 | -0.058 | 0.108 | -0.014 |
| scrapy | unreachable partners | 161 | 0.091 | 0.037 | 0.009 | -0.087 |
| scrapy | code lines | 161 | 0.491 | no score | 0.714 | no score |
| scrapy | past commits | 161 | 0.447 | no score | 0.601 | no score |
| scrapy | pack weight | 161 | 0.401 | -0.051 | 0.642 | 0.077 |
| scrapy | visible partners | 161 | 0.353 | 0.084 | 0.538 | 0.239 |
| sphinx | hidden partners | 190 | 0.312 | 0.041 | 0.400 | -0.098 |
| sphinx | hidden strength | 190 | 0.238 | 0.007 | 0.311 | -0.129 |
| sphinx | hidden share | 190 | 0.224 | 0.037 | 0.223 | -0.094 |
| sphinx | unreachable partners | 190 | 0.181 | 0.088 | 0.010 | -0.181 |
| sphinx | code lines | 190 | 0.278 | no score | 0.761 | no score |
| sphinx | past commits | 190 | 0.328 | no score | 0.423 | no score |
| sphinx | pack weight | 190 | 0.290 | 0.058 | 0.587 | -0.116 |
| sphinx | visible partners | 190 | 0.312 | 0.061 | 0.339 | -0.197 |
| mitmproxy | hidden partners | 223 | 0.148 | -0.115 | 0.021 | -0.306 |
| mitmproxy | hidden strength | 223 | 0.018 | -0.179 | -0.108 | -0.337 |
| mitmproxy | hidden share | 223 | 0.073 | -0.101 | -0.133 | -0.353 |
| mitmproxy | unreachable partners | 223 | 0.176 | 0.025 | -0.007 | -0.197 |
| mitmproxy | code lines | 223 | 0.332 | no score | 0.428 | no score |
| mitmproxy | past commits | 223 | 0.314 | no score | 0.300 | no score |
| mitmproxy | pack weight | 223 | 0.342 | 0.123 | 0.442 | 0.171 |
| mitmproxy | visible partners | 223 | 0.176 | -0.091 | 0.158 | -0.135 |
| matplotlib | hidden partners | 145 | 0.607 | 0.048 | 0.563 | -0.022 |
| matplotlib | hidden strength | 145 | 0.124 | 0.064 | 0.003 | -0.107 |
| matplotlib | hidden share | 145 | -0.008 | -0.145 | -0.050 | -0.185 |
| matplotlib | unreachable partners | 145 | 0.082 | 0.217 | -0.064 | 0.004 |
| matplotlib | code lines | 145 | 0.695 | no score | 0.698 | no score |
| matplotlib | past commits | 145 | 0.693 | no score | 0.670 | no score |
| matplotlib | pack weight | 145 | 0.712 | 0.197 | 0.712 | 0.199 |
| matplotlib | visible partners | 145 | 0.687 | 0.208 | 0.670 | 0.198 |
| sqlalchemy | hidden partners | 232 | 0.350 | 0.004 | 0.383 | 0.125 |
| sqlalchemy | hidden strength | 232 | 0.235 | -0.021 | 0.286 | 0.133 |
| sqlalchemy | hidden share | 232 | 0.098 | -0.108 | 0.165 | 0.100 |
| sqlalchemy | unreachable partners | 232 | 0.028 | 0.010 | 0.092 | 0.206 |
| sqlalchemy | code lines | 232 | 0.461 | no score | 0.749 | no score |
| sqlalchemy | past commits | 232 | 0.411 | no score | 0.419 | no score |
| sqlalchemy | pack weight | 232 | 0.420 | 0.012 | 0.664 | 0.016 |
| sqlalchemy | visible partners | 232 | 0.450 | 0.102 | 0.547 | 0.139 |

### Beside packages

These packages do not decide.

| Package | Measure | Files | Fixes plain | Fixes adjusted | Churn plain | Churn adjusted |
| --- | --- | --- | --- | --- | --- | --- |
| SuperAGI | hidden partners | 132 | 0.318 | 0.163 | 0.160 | -0.075 |
| SuperAGI | hidden strength | 132 | 0.229 | 0.123 | 0.014 | -0.143 |
| SuperAGI | hidden share | 132 | 0.131 | 0.019 | -0.029 | -0.183 |
| SuperAGI | unreachable partners | 132 | 0.265 | 0.106 | 0.135 | -0.092 |
| SuperAGI | code lines | 132 | 0.277 | no score | 0.435 | no score |
| SuperAGI | past commits | 132 | 0.336 | no score | 0.370 | no score |
| SuperAGI | pack weight | 132 | 0.132 | -0.044 | 0.326 | 0.082 |
| SuperAGI | visible partners | 132 | 0.318 | 0.171 | 0.303 | 0.129 |
| dagster | hidden partners | 574 | 0.278 | 0.045 | 0.487 | 0.065 |
| dagster | hidden strength | 574 | 0.221 | 0.028 | 0.408 | 0.083 |
| dagster | hidden share | 574 | 0.174 | -0.011 | 0.371 | 0.072 |
| dagster | unreachable partners | 574 | -0.051 | -0.077 | 0.050 | 0.034 |
| dagster | code lines | 574 | 0.520 | no score | 0.854 | no score |
| dagster | past commits | 574 | 0.335 | no score | 0.618 | no score |
| dagster | pack weight | 574 | 0.469 | -0.009 | 0.756 | -0.055 |
| dagster | visible partners | 574 | 0.383 | 0.081 | 0.647 | 0.117 |
| prefect | hidden partners | 448 | 0.305 | -0.017 | 0.387 | -0.117 |
| prefect | hidden strength | 448 | 0.202 | -0.059 | 0.257 | -0.171 |
| prefect | hidden share | 448 | 0.166 | -0.081 | 0.214 | -0.201 |
| prefect | unreachable partners | 448 | -0.047 | -0.066 | -0.099 | -0.207 |
| prefect | code lines | 448 | 0.605 | no score | 0.731 | no score |
| prefect | past commits | 448 | 0.498 | no score | 0.671 | no score |
| prefect | pack weight | 448 | 0.558 | 0.079 | 0.657 | 0.071 |
| prefect | visible partners | 448 | 0.512 | 0.164 | 0.657 | 0.236 |
| conda | hidden partners | 163 | 0.352 | 0.108 | 0.421 | 0.222 |
| conda | hidden strength | 163 | 0.248 | 0.056 | 0.299 | 0.164 |
| conda | hidden share | 163 | 0.164 | -0.006 | 0.210 | 0.106 |
| conda | unreachable partners | 163 | 0.008 | -0.064 | 0.056 | -0.021 |
| conda | code lines | 163 | 0.504 | no score | 0.718 | no score |
| conda | past commits | 163 | 0.394 | no score | 0.468 | no score |
| conda | pack weight | 163 | 0.407 | -0.166 | 0.657 | 0.008 |
| conda | visible partners | 163 | 0.446 | 0.162 | 0.503 | 0.100 |
| django | hidden partners | 715 | 0.461 | 0.064 | 0.491 | 0.027 |
| django | hidden strength | 715 | 0.342 | 0.002 | 0.378 | -0.003 |
| django | hidden share | 715 | 0.307 | -0.010 | 0.325 | -0.040 |
| django | unreachable partners | 715 | 0.196 | -0.035 | 0.219 | -0.038 |
| django | code lines | 715 | 0.634 | no score | 0.744 | no score |
| django | past commits | 715 | 0.596 | no score | 0.669 | no score |
| django | pack weight | 715 | 0.554 | -0.049 | 0.655 | -0.048 |
| django | visible partners | 715 | 0.521 | 0.110 | 0.581 | 0.125 |
| twisted | hidden partners | 430 | 0.185 | 0.041 | 0.217 | -0.020 |
| twisted | hidden strength | 430 | 0.089 | -0.010 | 0.076 | -0.095 |
| twisted | hidden share | 430 | 0.081 | -0.012 | 0.062 | -0.105 |
| twisted | unreachable partners | 430 | 0.113 | 0.025 | 0.076 | -0.077 |
| twisted | code lines | 430 | 0.385 | no score | 0.539 | no score |
| twisted | past commits | 430 | 0.303 | no score | 0.442 | no score |
| twisted | pack weight | 430 | 0.314 | -0.052 | 0.427 | -0.118 |
| twisted | visible partners | 430 | 0.247 | -0.005 | 0.400 | 0.070 |

## Packages

Distinct values count the files with 3 or more past commits.

| Package | Import root | Measured at | Counted until | Files | Files with 3 or more past commits | Files with 3 or more past commits and a later fix | Deleted before the end commit | Distinct hidden partners | Distinct hidden strength | Distinct hidden share | Distinct unreachable partners | Unreadable files | Fix label check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| celery | `celery` | `3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba` | `5c67264064e141411af2ed10ae7aa63d967a8d05` | 161 | 151 | 78 | 0.0% | 28 | 91 | 50 | 14 | none | 50 read, 3 not a fix, 2 too vague |
| pylint | `pylint` | `3e9e613bf5e84c9078466c8650209079a4e8ce4b` | `0cf049ca0afe03826f9124643bf9cb9cbdb2b341` | 172 | 170 | 62 | 0.0% | 23 | 86 | 37 | 17 | none | 50 read, 0 not a fix, 0 too vague |
| scrapy | `scrapy` | `37be9da4e4d65c90b26197b7efafde0f213e56b0` | `d2052b866c35f036d00307b80208b47ba1f9aa6f` | 170 | 161 | 47 | 4.1% | 16 | 104 | 29 | 10 | none | 50 read, 2 not a fix, 3 too vague |
| sphinx | `sphinx` | `19dfc3f5afa31407df2c009540237bd09731a51b` | `793bb7e01c2196250d2ac644d6cc85af3efb53b9` | 202 | 190 | 39 | 1.5% | 29 | 115 | 57 | 9 | none | 38 read, 4 not a fix, 2 too vague |
| mitmproxy | `mitmproxy` | `18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3` | `046618526875cad96d23043bef78b3ffd422b033` | 248 | 223 | 36 | 5.6% | 25 | 109 | 45 | 11 | none | 36 read, 5 not a fix, 1 too vague |
| matplotlib | `lib/matplotlib` | `7025fb9b5d35de66a3abcd51f0e15b87950f34f2` | `f8c028304a90dea3d20aa3dbae189cf698ae8f6b` | 152 | 145 | 74 | 0.0% | 43 | 123 | 69 | 20 | none | 50 read, 5 not a fix, 0 too vague |
| sqlalchemy | `lib/sqlalchemy` | `0683eb9b9b54f6a6f62a56a08868232328796c90` | `a754bdfeb83e5eff76a496a9368e37bb0b749850` | 242 | 232 | 63 | 2.9% | 31 | 145 | 78 | 11 | none | 50 read, 6 not a fix, 2 too vague |

### Beside packages

These packages do not decide.

| Package | Import root | Measured at | Counted until | Files | Files with 3 or more past commits | Files with 3 or more past commits and a later fix | Deleted before the end commit | Distinct hidden partners | Distinct hidden strength | Distinct hidden share | Distinct unreachable partners | Unreadable files | Fix label check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SuperAGI | `superagi` | `0ceb9eb68be57ce227ba594f6a2190594b407f97` | `c3c1982e7bd6a11cfed53c5a193ea502f924b1b6` | 216 | 132 | 52 | 2.3% | 12 | 52 | 18 | 10 | none | 47 read, 1 not a fix, 9 too vague |
| dagster | `python_modules/dagster/dagster` | `2650a72f196b0b501e302f8a9cf54d661a9e3b1f` | `afa38da5e107662d3b620bbb01cd3f53ba105c7e` | 652 | 574 | 171 | 2.6% | 21 | 229 | 74 | 4 | none | 50 read, 4 not a fix, 0 too vague |
| prefect | `src/prefect` | `1aa0186ddab86038d35cfcf9f0d2cc3d32471b03` | `8efb12f69b0cd25cb5e06d150daf435e9861d7c1` | 605 | 448 | 162 | 4.1% | 24 | 129 | 50 | 8 | none | 50 read, 0 not a fix, 0 too vague |
| conda | `conda` | `cc21508563912268649f207723fd5114fa21b906` | `ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6` | 190 | 163 | 56 | 10.0% | 26 | 87 | 52 | 3 | none | 30 read, 3 not a fix, 0 too vague |
| django | `django` | `3d819e23240ab6f903eb60d76237628981fd52b5` | `fe7b7dc8b47937e6e4e7979a8b2ec1ba0fa122b2` | 873 | 715 | 297 | 0.3% | 29 | 275 | 62 | 16 | none | 50 read, 11 not a fix, 10 too vague |
| twisted | `src/twisted` | `0e4ee19218e2bf02de8324e909626afb99e8829e` | `8ea2370e8d34e71ff6765ab4739419e309230486` | 436 | 430 | 53 | 0.0% | 14 | 187 | 50 | 11 | none | 50 read, 30 not a fix, 3 too vague |

## Extra runs

These runs do not decide. Each shows the scores against later fixes, adjusted for code lines and past commits.

### every non-test module

| Package | Files | hidden partners | hidden strength | hidden share | unreachable partners | pack weight |
| --- | --- | --- | --- | --- | --- | --- |
| celery | 161 | 0.083 | 0.058 | -0.052 | 0.140 | 0.103 |
| pylint | 172 | -0.057 | -0.065 | -0.062 | -0.016 | -0.008 |
| scrapy | 170 | 0.011 | -0.010 | -0.069 | 0.031 | -0.055 |
| sphinx | 202 | 0.059 | 0.016 | 0.039 | 0.088 | 0.074 |
| mitmproxy | 248 | -0.112 | -0.176 | -0.106 | 0.027 | 0.114 |
| matplotlib | 152 | 0.049 | 0.043 | -0.154 | 0.209 | 0.221 |
| sqlalchemy | 242 | 0.003 | -0.026 | -0.112 | 0.006 | 0.014 |

The rule would say: hidden partners fails, hidden strength fails, hidden share fails, unreachable partners cannot be told.

### `TYPE_CHECKING` imports left out

| Package | Files | hidden partners | hidden strength | hidden share | unreachable partners | pack weight |
| --- | --- | --- | --- | --- | --- | --- |
| celery | 151 | 0.088 | 0.069 | -0.019 | 0.138 | 0.109 |
| pylint | 170 | -0.082 | -0.101 | -0.090 | -0.009 | -0.004 |
| scrapy | 161 | 0.034 | 0.026 | -0.030 | 0.063 | -0.051 |
| sphinx | 190 | 0.086 | 0.069 | 0.115 | 0.120 | 0.058 |
| mitmproxy | 223 | -0.115 | -0.179 | -0.101 | -0.046 | 0.123 |
| matplotlib | 145 | 0.050 | 0.070 | -0.140 | 0.217 | 0.197 |
| sqlalchemy | 232 | 0.019 | -0.007 | -0.105 | 0.037 | 0.012 |

The rule would say: hidden partners fails, hidden strength fails, hidden share fails, unreachable partners cannot be told.

### files deleted before the end commit left out

| Package | Files | hidden partners | hidden strength | hidden share | unreachable partners | pack weight |
| --- | --- | --- | --- | --- | --- | --- |
| celery | 151 | 0.071 | 0.059 | -0.052 | 0.138 | 0.109 |
| pylint | 170 | -0.059 | -0.065 | -0.063 | -0.018 | -0.004 |
| scrapy | 154 | 0.021 | 0.009 | -0.050 | 0.054 | -0.060 |
| sphinx | 187 | 0.044 | 0.009 | 0.042 | 0.096 | 0.060 |
| mitmproxy | 210 | -0.134 | -0.199 | -0.111 | 0.016 | 0.134 |
| matplotlib | 145 | 0.048 | 0.064 | -0.145 | 0.217 | 0.197 |
| sqlalchemy | 225 | 0.013 | -0.011 | -0.105 | 0.017 | 0.012 |

The rule would say: hidden partners fails, hidden strength fails, hidden share fails, unreachable partners cannot be told.

## Hidden pairs

### celery

The 5 hidden pairs of celery that share the most commits up to `3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `celery/worker/__init__.py` | `celery/worker/consumer/consumer.py` | 54 | no |
| `celery/bin/worker.py` | `celery/worker/__init__.py` | 44 | yes |
| `celery/app/amqp.py` | `celery/app/base.py` | 36 | yes |
| `celery/app/base.py` | `celery/app/task.py` | 35 | yes |
| `celery/worker/consumer/consumer.py` | `celery/worker/request.py` | 34 | yes |

### pylint

The 5 hidden pairs of pylint that share the most commits up to `3e9e613bf5e84c9078466c8650209079a4e8ce4b`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `pylint/lint/__init__.py` | `pylint/utils/__init__.py` | 68 | yes |
| `pylint/checkers/base/__init__.py` | `pylint/checkers/utils.py` | 40 | yes |
| `pylint/checkers/base/__init__.py` | `pylint/checkers/classes/__init__.py` | 32 | no |
| `pylint/checkers/base/__init__.py` | `pylint/checkers/variables.py` | 32 | no |
| `pylint/checkers/base/__init__.py` | `pylint/checkers/typecheck.py` | 31 | no |

### scrapy

The 5 hidden pairs of scrapy that share the most commits up to `37be9da4e4d65c90b26197b7efafde0f213e56b0`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `scrapy/commands/crawl.py` | `scrapy/commands/runspider.py` | 20 | no |
| `scrapy/extensions/feedexport.py` | `scrapy/settings/default_settings.py` | 19 | yes |
| `scrapy/core/engine.py` | `scrapy/settings/default_settings.py` | 15 | yes |
| `scrapy/core/downloader/middleware.py` | `scrapy/core/spidermw.py` | 13 | yes |
| `scrapy/downloadermiddlewares/httpcache.py` | `scrapy/settings/default_settings.py` | 13 | yes |

### sphinx

The 5 hidden pairs of sphinx that share the most commits up to `19dfc3f5afa31407df2c009540237bd09731a51b`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `sphinx/domains/c/__init__.py` | `sphinx/domains/cpp/__init__.py` | 65 | yes |
| `sphinx/writers/html.py` | `sphinx/writers/latex.py` | 56 | yes |
| `sphinx/environment/__init__.py` | `sphinx/util/__init__.py` | 42 | yes |
| `sphinx/writers/latex.py` | `sphinx/writers/text.py` | 40 | yes |
| `sphinx/writers/manpage.py` | `sphinx/writers/texinfo.py` | 36 | no |

### mitmproxy

The 5 hidden pairs of mitmproxy that share the most commits up to `18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `mitmproxy/tools/console/flowlist.py` | `mitmproxy/tools/console/flowview.py` | 68 | yes |
| `mitmproxy/tools/console/__init__.py` | `mitmproxy/tools/console/flowview.py` | 43 | yes |
| `mitmproxy/options.py` | `mitmproxy/tools/cmdline.py` | 41 | no |
| `mitmproxy/proxy/server.py` | `mitmproxy/tools/cmdline.py` | 34 | no |
| `mitmproxy/proxy/server.py` | `mitmproxy/tools/dump.py` | 32 | yes |

### matplotlib

The 5 hidden pairs of matplotlib that share the most commits up to `7025fb9b5d35de66a3abcd51f0e15b87950f34f2`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `lib/matplotlib/axes/_axes.py` | `lib/matplotlib/pyplot.py` | 184 | yes |
| `lib/matplotlib/axes/_axes.py` | `lib/matplotlib/figure.py` | 125 | yes |
| `lib/matplotlib/backends/backend_pdf.py` | `lib/matplotlib/backends/backend_ps.py` | 110 | no |
| `lib/matplotlib/axes/_axes.py` | `lib/matplotlib/backend_bases.py` | 88 | yes |
| `lib/matplotlib/backends/backend_ps.py` | `lib/matplotlib/backends/backend_svg.py` | 82 | no |

### sqlalchemy

The 5 hidden pairs of sqlalchemy that share the most commits up to `0683eb9b9b54f6a6f62a56a08868232328796c90`, ties broken by path.

| First module | Second module | Shared commits | Joined by imports |
| --- | --- | --- | --- |
| `lib/sqlalchemy/sql/compiler.py` | `lib/sqlalchemy/sql/expression.py` | 171 | yes |
| `lib/sqlalchemy/schema.py` | `lib/sqlalchemy/sql/expression.py` | 92 | yes |
| `lib/sqlalchemy/schema.py` | `lib/sqlalchemy/sql/compiler.py` | 62 | yes |
| `lib/sqlalchemy/dialects/mysql/base.py` | `lib/sqlalchemy/dialects/postgresql/base.py` | 60 | no |
| `lib/sqlalchemy/engine/base.py` | `lib/sqlalchemy/pool/base.py` | 59 | yes |
