"""A stub, an overload and an async function are judged by their decorators and bodies."""

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.test_burden.functions import measure_source

SAMPLE_PATH = 'sample.py'


class TestJudgedFunctions:
    stub_bodies = ('pass', '...', '"""Note."""', '"""Note."""\n    pass', 'pass\n    ...')
    stub_template = 'def stub():\n    {body}\n\n\ndef kept():\n    return 1\n'
    overload_template = '{decorator}\ndef stub():\n    {body}\n\n\ndef kept():\n    return 1\n'
    overloads = ('@overload', '@typing.overload', '@t.overload')
    stub_sources = st.builds(stub_template.format, body=st.sampled_from(stub_bodies))
    overload_sources = st.builds(
        overload_template.format,
        decorator=st.sampled_from(overloads),
        body=st.sampled_from((*stub_bodies, 'return 1')),
    )
    async_source = 'async def fetch(url):\n    return await url\n'

    def list_names(self, source: str) -> set[str]:
        return {measure.name for measure in measure_source(source, SAMPLE_PATH)}

    @given(source=stub_sources)
    @example(source=stub_template.format(body='...'))
    def test_a_stub_is_left_out(self, source: str) -> None:
        assert self.list_names(source) == {'kept'}

    @given(source=overload_sources)
    @example(source=overload_template.format(decorator='@overload', body='...'))
    def test_an_overload_is_left_out(self, source: str) -> None:
        assert self.list_names(source) == {'kept'}

    def test_an_async_function_is_measured(self) -> None:
        assert self.list_names(self.async_source) == {'fetch'}
