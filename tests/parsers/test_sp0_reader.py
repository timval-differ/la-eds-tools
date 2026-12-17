import os.path

import pytest

from laeds_tools.parsers.sp0_reader import parse_sp0_bytes, read_sp0

EXAMPLE = os.path.join(
    os.path.dirname(__file__), os.pardir, 'data', 'example_light-on.sp0'
)


def test_read_example():
    spec = read_sp0(EXAMPLE)

    assert spec.software_version == 'Iridium V5.13'
    assert spec.number_of_channels == 4096  # noqa: PLR2004
    assert sum(spec.counts) == 873943  # noqa: PLR2004
    assert max(spec.counts) == 32441  # noqa: PLR2004
    assert spec.settings['kV'] == 30  # noqa: PLR2004
    assert spec.settings['nA'] == 0.1  # noqa: PLR2004
    # ",Incid" in the file and repeated "High" names are cleaned up
    assert spec.settings['Incid'] == 45  # noqa: PLR2004
    assert 'NormHigh' in spec.settings
    assert spec.blocks['EnergyCalibrationInformation'] == {
        'CalZero': 0,
        'CalGain': 5,
        'LowestEnergy': 0.4,
    }
    assert spec.parameters['Number of Channels'] == 4096  # noqa: PLR2004


def test_reads_file_without_version_line(tmp_path):
    # Some exports start at the 'Spectrum' line, without 'Iridium V5.13'.
    with open(EXAMPLE, encoding='ascii') as f:
        lines = f.read().splitlines()
    no_version = tmp_path / 'no_version.sp0'
    no_version.write_text('\n'.join(lines[1:]) + '\n')

    spec = read_sp0(str(no_version))
    full = read_sp0(EXAMPLE)

    assert spec.software_version is None
    assert spec.preamble == full.preamble
    assert spec.settings == full.settings
    assert spec.blocks == full.blocks
    assert spec.counts == full.counts


def test_rejects_non_iridium(tmp_path):
    bad = tmp_path / 'bad.sp0'
    bad.write_text('something else\n')
    with pytest.raises(ValueError, match='not an Iridium'):
        read_sp0(str(bad))


def test_rejects_channel_count_mismatch(tmp_path):
    with open(EXAMPLE, encoding='ascii') as f:
        lines = f.read().splitlines()
    truncated = tmp_path / 'short.sp0'
    truncated.write_text('\n'.join(lines[:-10]) + '\n')
    with pytest.raises(ValueError, match='4096 channels but found 4086'):
        read_sp0(str(truncated))


def _sp0(settings: str, rows: str = '', counts: str = ' 1\n 2\n') -> bytes:
    return f'Iridium V5.13\nSpectrum\n{settings}{rows}{counts}'.encode('latin-1')


@pytest.mark.parametrize(
    'content, message',
    [
        pytest.param(b'', 'not an Iridium', id='empty-file'),
        pytest.param(
            b'Iridium V5.13\nSpectrum\n', 'settings rows not found', id='no-settings'
        ),
        pytest.param(
            b'Iridium V5.13\n"Name","kV"\n',
            'settings rows not found',
            id='settings-names-without-values',
        ),
        pytest.param(
            _sp0('"Name","kV"\n"x"\n'),
            'settings header has 2 names but 1 values',
            id='settings-names-and-values-differ',
        ),
        pytest.param(
            _sp0('"Name"\n"x"\n', '"Number of Channels",2,3\n'),
            r'^bad\.sp0:5: expected "key",value',
            id='parameter-row-with-two-values',
        ),
        pytest.param(
            _sp0('"Name"\n"x"\n', counts=' 1\n 2.5\n'),
            'non-integer value in channel data',
            id='non-integer-count',
        ),
    ],
)
def test_rejects_malformed_content(content, message):
    with pytest.raises(ValueError, match=message):
        parse_sp0_bytes(content, source='bad.sp0')


def test_repeated_setting_names_are_kept_apart():
    spec = parse_sp0_bytes(_sp0('"Name","Mtch","Mtch","High"\n"x",1,2,3\n'))
    assert spec.settings == {'Name': 'x', 'Mtch': 1, 'Mtch_2': 2, 'High': 3}


def test_non_ascii_bytes_in_the_settings_are_read():
    spec = parse_sp0_bytes(_sp0('"Name","T\xb0"\n"25\xb0C",30\n'))
    assert spec.settings == {'Name': '25°C', 'T°': 30}
    assert spec.counts == [1, 2]
