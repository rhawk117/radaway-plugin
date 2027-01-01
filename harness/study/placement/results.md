# Placement drift study

Headline: plain drift fails, supported by 0 of 4 packages.

## Verdicts

| Formula | Verdict | Supporting packages | Combined score | Combined lead |
| --- | --- | --- | --- | --- |
| plain drift | fails | 0 of 4 | -0.028 (-0.098 to 0.041) | -0.006 (-0.106 to 0.094) |
| move gain | fails | 0 of 4 | -0.020 (-0.088 to 0.048) | 0.002 (-0.096 to 0.100) |
| outside share | fails | 1 of 4 | 0.026 (-0.039 to 0.091) | 0.048 (-0.047 to 0.144) |

Ranges are 95% ranges of the average over the packages.

## Formulas by package

Every score here is adjusted for code lines and importer count.

| Formula | Package | Score | Pack score | Lead | Churn score | Pack churn score | Supports |
| --- | --- | --- | --- | --- | --- | --- | --- |
| plain drift | SuperAGI | -0.011 | -0.039 | 0.028 | -0.019 | -0.031 | no |
| plain drift | dagster | 0.130 | -0.012 | 0.142 | -0.004 | 0.029 | no |
| plain drift | prefect | -0.093 | 0.094 | -0.187 | -0.098 | 0.155 | no |
| plain drift | conda | -0.139 | -0.131 | -0.007 | -0.148 | -0.033 | no |
| move gain | SuperAGI | -0.032 | -0.039 | 0.007 | 0.039 | -0.031 | no |
| move gain | dagster | 0.018 | -0.012 | 0.030 | 0.055 | 0.029 | no |
| move gain | prefect | 0.069 | 0.094 | -0.025 | -0.011 | 0.155 | no |
| move gain | conda | -0.134 | -0.131 | -0.003 | -0.087 | -0.033 | no |
| outside share | SuperAGI | 0.129 | -0.039 | 0.168 | 0.016 | -0.031 | yes |
| outside share | dagster | 0.026 | -0.012 | 0.038 | 0.130 | 0.029 | no |
| outside share | prefect | -0.028 | 0.094 | -0.122 | -0.060 | 0.155 | no |
| outside share | conda | -0.022 | -0.131 | 0.109 | 0.068 | -0.033 | no |

## Correlations

Code lines and importer count have no adjusted score because they are what is removed. A missing score prints as no score.

| Package | Measure | Files | Fixes plain | Fixes adjusted | Churn plain | Churn adjusted |
| --- | --- | --- | --- | --- | --- | --- |
| SuperAGI | plain drift | 137 | -0.018 | -0.011 | 0.016 | -0.019 |
| SuperAGI | move gain | 137 | -0.032 | -0.032 | 0.073 | 0.039 |
| SuperAGI | outside share | 137 | 0.148 | 0.129 | 0.108 | 0.016 |
| SuperAGI | code lines | 137 | 0.234 | no score | 0.399 | no score |
| SuperAGI | importer count | 137 | -0.011 | no score | 0.124 | no score |
| SuperAGI | pack weight | 137 | 0.150 | -0.039 | 0.259 | -0.031 |
| dagster | plain drift | 489 | 0.166 | 0.130 | 0.106 | -0.004 |
| dagster | move gain | 489 | -0.061 | 0.018 | -0.088 | 0.055 |
| dagster | outside share | 489 | 0.037 | 0.026 | 0.108 | 0.130 |
| dagster | code lines | 489 | 0.463 | no score | 0.758 | no score |
| dagster | importer count | 489 | 0.161 | no score | 0.344 | no score |
| dagster | pack weight | 489 | 0.419 | -0.012 | 0.696 | 0.029 |
| prefect | plain drift | 354 | -0.078 | -0.093 | -0.078 | -0.098 |
| prefect | move gain | 354 | -0.019 | 0.069 | -0.098 | -0.011 |
| prefect | outside share | 354 | 0.066 | -0.028 | 0.077 | -0.060 |
| prefect | code lines | 354 | 0.621 | no score | 0.808 | no score |
| prefect | importer count | 354 | 0.156 | no score | 0.189 | no score |
| prefect | pack weight | 354 | 0.589 | 0.094 | 0.764 | 0.155 |
| conda | plain drift | 156 | 0.054 | -0.139 | -0.027 | -0.148 |
| conda | move gain | 156 | -0.013 | -0.134 | -0.032 | -0.087 |
| conda | outside share | 156 | 0.162 | -0.022 | 0.216 | 0.068 |
| conda | code lines | 156 | 0.497 | no score | 0.686 | no score |
| conda | importer count | 156 | 0.405 | no score | 0.251 | no score |
| conda | pack weight | 156 | 0.376 | -0.131 | 0.602 | -0.033 |

## Packages

Distinct values count the files with an importer.

| Package | Import root | Measured at | Counted until | Files | Files with an importer | Files with an importer and a later fix | Deleted before the end commit | Distinct plain drift | Distinct move gain | Distinct outside share | Unreadable files | Fix label check |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SuperAGI | `superagi` | `0ceb9eb68be57ce227ba594f6a2190594b407f97` | `c3c1982e7bd6a11cfed53c5a193ea502f924b1b6` | 216 | 137 | 48 | 2.3% | 4 | 21 | 25 | none | 47 read, 1 not a fix, 9 too vague |
| dagster | `python_modules/dagster/dagster` | `2650a72f196b0b501e302f8a9cf54d661a9e3b1f` | `afa38da5e107662d3b620bbb01cd3f53ba105c7e` | 652 | 489 | 164 | 2.6% | 5 | 80 | 160 | none | 50 read, 4 not a fix, 0 too vague |
| prefect | `src/prefect` | `1aa0186ddab86038d35cfcf9f0d2cc3d32471b03` | `8efb12f69b0cd25cb5e06d150daf435e9861d7c1` | 605 | 354 | 160 | 4.1% | 5 | 52 | 89 | none | 50 read, 0 not a fix, 0 too vague |
| conda | `conda` | `cc21508563912268649f207723fd5114fa21b906` | `ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6` | 190 | 156 | 54 | 10.0% | 4 | 32 | 60 | none | 30 read, 3 not a fix, 0 too vague |

## Extra runs

These runs do not decide. Each shows the scores against later fixes, adjusted for code lines and importer count.

### files with no importer scored 0

| Package | Files | plain drift | move gain | outside share | pack weight |
| --- | --- | --- | --- | --- | --- |
| SuperAGI | 216 | 0.003 | -0.008 | 0.112 | -0.064 |
| dagster | 652 | 0.111 | 0.012 | 0.017 | -0.008 |
| prefect | 605 | -0.140 | -0.002 | 0.044 | 0.091 |
| conda | 190 | -0.131 | -0.133 | -0.076 | -0.088 |

The rule would say: plain drift fails, move gain fails, outside share fails.

### `TYPE_CHECKING` imports left out

| Package | Files | plain drift | move gain | outside share | pack weight |
| --- | --- | --- | --- | --- | --- |
| SuperAGI | 137 | -0.011 | -0.032 | 0.129 | -0.039 |
| dagster | 488 | 0.131 | 0.028 | 0.029 | -0.011 |
| prefect | 351 | -0.089 | 0.077 | -0.024 | 0.095 |
| conda | 156 | -0.144 | -0.126 | -0.021 | -0.136 |

The rule would say: plain drift fails, move gain fails, outside share fails.

### files deleted before the end commit left out

| Package | Files | plain drift | move gain | outside share | pack weight |
| --- | --- | --- | --- | --- | --- |
| SuperAGI | 136 | -0.018 | -0.039 | 0.127 | -0.040 |
| dagster | 481 | 0.136 | 0.030 | 0.024 | -0.013 |
| prefect | 334 | -0.094 | 0.066 | -0.044 | 0.116 |
| conda | 146 | -0.139 | -0.132 | -0.023 | -0.151 |

The rule would say: plain drift fails, move gain fails, outside share fails.

## Listing

The 10 modules of SuperAGI with the highest drift at `c3c1982e7bd6a11cfed53c5a193ea502f924b1b6`, ties broken by path.

| Module | Drift | Deepest common folder of importers | Importer folders |
| --- | --- | --- | --- |
| `superagi/helper/calendar_date.py` | 3 | `superagi/tools/google_calendar` | `superagi/tools/google_calendar` (2) |
| `superagi/helper/google_calendar_creds.py` | 3 | `superagi/tools/google_calendar` | `superagi/tools/google_calendar` (4) |
| `superagi/helper/google_search.py` | 3 | `superagi/tools/google_search` | `superagi/tools/google_search` (1) |
| `superagi/helper/google_serp.py` | 3 | `superagi/tools/google_serp_search` | `superagi/tools/google_serp_search` (1) |
| `superagi/helper/imap_email.py` | 3 | `superagi/tools/email` | `superagi/tools/email` (3) |
| `superagi/helper/read_email.py` | 3 | `superagi/tools/email` | `superagi/tools/email` (1) |
| `superagi/helper/twitter_helper.py` | 3 | `superagi/tools/twitter` | `superagi/tools/twitter` (1) |
| `superagi/helper/validate_csv.py` | 3 | `superagi/tools/file` | `superagi/tools/file` (1) |
| `superagi/image_llms/openai_dalle.py` | 3 | `superagi/tools/image_generation` | `superagi/tools/image_generation` (1) |
| `superagi/tools/google_calendar/google_calendar_toolkit.py` | 3 | `superagi/agent` | `superagi/agent` (1) |
