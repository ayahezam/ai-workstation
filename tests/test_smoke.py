from uwu import __version__


def test_version():
    assert __version__


def test_cli_main(capsys):
    from uwu.cli import main

    assert main([]) == 0
    assert "Orion" in capsys.readouterr().out
