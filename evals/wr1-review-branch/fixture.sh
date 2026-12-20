#!/usr/bin/env bash
set -euo pipefail

commit_fixture() {
  git init -q -b main
  git add -A
  git -c user.name=fixture -c user.email=fixture@example.com commit -qm "$1"
}

cat >pyproject.toml <<'RADAWAY_FIXTURE'
[project]
name = "billing"
version = "0.1.0"
requires-python = ">=3.12"

[dependency-groups]
dev = ["pytest>=8"]

[tool.pytest.ini_options]
pythonpath = ["src"]
RADAWAY_FIXTURE
mkdir -p src/billing
cat >src/billing/__init__.py <<'RADAWAY_FIXTURE'

RADAWAY_FIXTURE
mkdir -p src/billing
cat >src/billing/invoices.py <<'RADAWAY_FIXTURE'
"""Invoice rendering."""

from billing.orders import Order


def render_invoice(order: Order, currency: str = 'USD', locale: str = 'en', compact: bool = False) -> str:
    if order.status == 'paid' or order.status == 'shipped':
        amount = order.total_cents / 100
        return f'{order.order_id}: {amount:.2f} {currency}'
    return f'{order.order_id}: unpaid'


def render_all(orders: list[Order]) -> list[str]:
    paid = [o for o in orders if o.status == 'paid']
    shipped = [o for o in orders if o.status == 'shipped']
    return [render_invoice(o) for o in [*paid, *shipped]]
RADAWAY_FIXTURE
mkdir -p src/billing
cat >src/billing/orders.py <<'RADAWAY_FIXTURE'
"""Orders and what can happen to them."""

from dataclasses import dataclass


@dataclass
class Order:
    order_id: str
    status: str
    total_cents: int
    paid: bool
    shipped: bool
    refunded: bool


def describe_order(order: Order) -> str:
    if order.status == 'paid':
        return 'awaiting shipment'
    if order.status == 'shipped':
        return 'on its way'
    return 'pending'
RADAWAY_FIXTURE
mkdir -p src/billing
cat >src/billing/refunds.py <<'RADAWAY_FIXTURE'
"""Refund decisions."""

from billing.orders import Order


def refund_order(order: Order) -> int | None:
    if order.status == 'shipped':
        try:
            return order.total_cents
        except Exception:
            return None
    return None
RADAWAY_FIXTURE
mkdir -p tests
cat >tests/test_invoices.py <<'RADAWAY_FIXTURE'
from billing.invoices import render_all, render_invoice
from billing.orders import Order


def make_order(status: str, cents: int = 1250) -> Order:
    return Order('A-1', status, cents, paid=False, shipped=False, refunded=False)


def test_render_paid_invoice() -> None:
    assert render_invoice(make_order('paid')) == 'A-1: 12.50 USD'


def test_render_all_keeps_paid_before_shipped() -> None:
    rendered = render_all([make_order('shipped', 100), make_order('paid', 200)])
    assert rendered == ['A-1: 2.00 USD', 'A-1: 1.00 USD']
RADAWAY_FIXTURE
cat >uv.lock <<'RADAWAY_FIXTURE'
version = 1
revision = 3
requires-python = ">=3.12"

[[package]]
name = "billing"
version = "0.1.0"
source = { virtual = "." }

[package.dev-dependencies]
dev = [
    { name = "pytest" },
]

[package.metadata]

[package.metadata.requires-dev]
dev = [{ name = "pytest", specifier = ">=8" }]

[[package]]
name = "colorama"
version = "0.4.6"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/packages/d8/53/6f443c9a4a8358a93a6792e2acffb9d9d5cb0a5cfd8802644b7b1c9a02e4/colorama-0.4.6.tar.gz", hash = "sha256:08695f5cb7ed6e0531a20572697297273c47b8cae5a63ffc6d6ed5c201be6e44", size = 27697, upload-time = "2022-10-25T02:36:22.414Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/d1/d6/3965ed04c63042e047cb6a3e6ed1a63a35087b6a609aa3a15ed8ac56c221/colorama-0.4.6-py2.py3-none-any.whl", hash = "sha256:4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6", size = 25335, upload-time = "2022-10-25T02:36:20.889Z" },
]

[[package]]
name = "iniconfig"
version = "2.3.1"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/packages/01/e1/2069291243c926a2ff1cd706c7f3eeb9b62144bf60f77c9fb9ff2fb26bd3/iniconfig-2.3.1.tar.gz", hash = "sha256:67f4b9c50da0dedf52af349e7749a80a9057a5031199791b906c3bb3ae878960", size = 21209, upload-time = "2026-10-06T22:48:38.076Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/56/43/4ca9e49d27a1fcf6bece6f6aec0ea46bb9112489b93d4b688fb415457bdb/iniconfig-2.3.1-py3-none-any.whl", hash = "sha256:9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7", size = 7552, upload-time = "2026-10-06T22:48:36.959Z" },
]

[[package]]
name = "packaging"
version = "26.4"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/packages/c3/75/ffb1dc0ed12352139fb4ca0e3fde4325a23e3d0f3f40efe89717bc4f557b/packaging-26.4.tar.gz", hash = "sha256:c4b671c41ddb9bf26e543c37723610d28fb6bf7affc4da17cf048d419d2c062a", size = 355877, upload-time = "2026-11-23T21:44:11.152Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl", hash = "sha256:81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2", size = 140049, upload-time = "2026-11-23T21:44:09.531Z" },
]

[[package]]
name = "pluggy"
version = "1.7.0"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/packages/bf/db/7fc19e6f2dc92a966727031389fc2e08b558f0f25eb7403c1119ad4713cd/pluggy-1.7.0.tar.gz", hash = "sha256:d1eaa46ebb595891b860ab086b4d09c8588af65ebd4361b8e8f4bb8920b90ba8", size = 123304, upload-time = "2026-10-15T09:50:58.343Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/40/9e/2b38731e0fc536806f16490e1a12d7f0dc2a1235aa8cc07bcc75416a7daa/pluggy-1.7.0-py3-none-any.whl", hash = "sha256:7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec", size = 27082, upload-time = "2026-10-15T09:50:56.808Z" },
]

[[package]]
name = "pygments"
version = "2.21.0"
source = { registry = "https://pypi.org/simple" }
sdist = { url = "https://files.pythonhosted.org/packages/49/2e/ced460408999b33da6b31b0021b0f37d329e202d4169aeb164493778f25b/pygments-2.21.0.tar.gz", hash = "sha256:610ca751c9bc2492b38eb9a38a7fbc93edbbb2d7182edaf34e66ae493dee5c8c", size = 5005329, upload-time = "2026-08-17T08:02:48.824Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/71/46/17f022dd3e953bf20a04a028a21ec746d942f8d2af30fa0f124fa0e6a684/pygments-2.21.0-py3-none-any.whl", hash = "sha256:2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9", size = 1250147, upload-time = "2026-08-17T08:02:44.912Z" },
]

[[package]]
name = "pytest"
version = "9.2.0"
source = { registry = "https://pypi.org/simple" }
dependencies = [
    { name = "colorama", marker = "sys_platform == 'win32'" },
    { name = "iniconfig" },
    { name = "packaging" },
    { name = "pluggy" },
    { name = "pygments" },
]
sdist = { url = "https://files.pythonhosted.org/packages/79/42/bb4641652e58dedeac2ec51abc1f8cae4fee4ec63899a0999016229a0f2a/pytest-9.2.0.tar.gz", hash = "sha256:97c4f3b1f3c7414aa36465e09b8220f1d03627993bd51b1282e193753c80557b", size = 1797555, upload-time = "2026-10-27T21:30:20.728Z" }
wheels = [
    { url = "https://files.pythonhosted.org/packages/51/39/1f5d8c8877a0fa327db959c19341d4be61660de1ab6b7391f9eb805bcd67/pytest-9.2.0-py3-none-any.whl", hash = "sha256:07acdcf88ec174f907dc01af70bf52d49b014bbab03faeeade31c96b18c2e588", size = 411776, upload-time = "2026-10-27T21:30:19.131Z" },
]
RADAWAY_FIXTURE
cat >physician-report.md <<'RADAWAY_FIXTURE'
# Wasteland Physician: src/billing (paths)

**Judgment.** Order status is a string compared in five places, and Order also carries three booleans that can disagree with it. Every new status edits three modules.

## Findings
| id | severity | blocking | where | window (evidence) | rot underneath | cost when requirements change | fix |
|---|---|---|---|---|---|---|---|
| F1 | High | yes | src/billing/orders.py:7 | scattered-discriminator: Order.status is switched on at 7 sites in 3 files | status is an unnamed string set; paid/shipped/refunded bools duplicate it | a new status edits orders, invoices and refunds | `type OrderStatus = Literal['pending', 'paid', 'shipped', 'refunded']`; drop the three bools |
| F2 | High | yes | src/billing/refunds.py:9 | flow-failure-as-none | a refund failure becomes None, indistinguishable from "not refundable" | callers cannot tell why nothing was refunded | let it raise; return a typed refusal |
| F3 | Medium | no | src/billing/invoices.py:6 | dead-flexibility: locale, compact never set | options nobody uses | every caller reads a signature with two dead options | delete locale and compact |
| F4 | Medium | no | src/billing/invoices.py:13 | partition-twice, idiom-unpack-concat | orders filtered twice by status, then glued back | adding a status adds a third comprehension | group once by status |
| F5 | Low | no | src/billing/invoices.py:8 | idiom-magic-literal | cents-to-units divisor unnamed | a currency without cents silently breaks | name it on the type that owns money |

verdict: HOLD
RADAWAY_FIXTURE

commit_fixture baseline

git checkout -q -b feature
cat >>src/billing/refunds.py <<'RADAWAY_FIXTURE'


def refund_if_paid(order, amount):
    if order.status == 'paid':
        try:
            return amount
        except ValueError:
            return None
    return 0
RADAWAY_FIXTURE
git add -A
git -c user.name=fixture -c user.email=fixture@example.com commit -qm "feat: refund paid orders"
