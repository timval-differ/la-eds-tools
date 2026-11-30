from importlib.metadata import entry_points


def test_no_normalizer_entry_point():
    # The cookiecutter template shipped a normalizer that overwrote
    # results.material.elements with ['C', 'O'] on every entry in the
    # deployment, breaking element search for other plugins' entries.
    laeds_eps = [
        ep
        for ep in entry_points(group='nomad.plugin')
        if ep.value.startswith('laeds_tools.')
    ]
    assert laeds_eps, 'laeds_tools entry points not found; is the package installed?'
    assert not any('normalizer' in ep.value for ep in laeds_eps)
