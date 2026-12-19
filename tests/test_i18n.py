"""Testes do sistema de idiomas (i18n), persistência e troca em tempo real."""
from __future__ import annotations

import ast
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QToolButton  # noqa: E402

from app import i18n, i18n_de, i18n_en, i18n_es, i18n_fr, i18n_it  # noqa: E402
from app.config import Config  # noqa: E402
from app.database import Database  # noqa: E402
from app.delegates import status_label  # noqa: E402
from app.dialogs import SettingsDialog  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from app.youtube import YouTubePage  # noqa: E402
import main as entry  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, label: str) -> None:
    if cond:
        print(f"  OK   {label}")
    else:
        print(f"  FAIL {label}")
        FAILS.append(label)


class DummyBridge(QObject):
    message = Signal(str)


def _menu_texts(win: MainWindow) -> list[str]:
    return [b.text() for b in win.findChildren(QToolButton) if b.objectName() == "topMenu"]


def test_catalogos() -> None:
    print("== catálogos e detecção ==")
    codes = [code for code, _ in i18n.LANGUAGES]
    check(codes == ["pt", "en", "es", "fr", "de", "it"], f"6 idiomas na lista: {codes}")
    check(i18n.detect_system_language() in i18n.SUPPORTED, "detect_system_language retorna idioma suportado")
    check(i18n.normalize_language("pt_BR") == "pt", "normaliza pt_BR -> pt")
    check(i18n.normalize_language("en-US") == "en", "normaliza en-US -> en")
    check(i18n.normalize_language("es_419") == "es", "normaliza es_419 -> es")
    check(i18n.normalize_language("xx") == "", "idioma desconhecido -> vazio")
    catalogs = {"en": i18n_en.TRANSLATIONS, "es": i18n_es.TRANSLATIONS, "fr": i18n_fr.TRANSLATIONS,
                "de": i18n_de.TRANSLATIONS, "it": i18n_it.TRANSLATIONS}
    base = set(catalogs["en"])
    for code, cat in catalogs.items():
        check(set(cat) == base, f"catálogo {code} tem as mesmas chaves do en ({len(cat)})")
        empty = [k for k, v in cat.items() if not isinstance(v, str) or not v.strip()]
        check(not empty, f"catálogo {code} sem traduções vazias")
    # todas as chaves estáticas tr("...") do código existem no catálogo
    used: set[str] = set()
    for path in [*sorted((ROOT / "app").glob("*.py")), ROOT / "main.py"]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr"
                    and node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                used.add(node.args[0].value)
    missing = sorted(k for k in used if k not in base)
    check(not missing, f"todas as chaves tr() estáticas estão no catálogo ({len(used)}) {missing[:5]}")
    # tr() por idioma e fallback
    for code in ("en", "es", "fr", "de", "it"):
        i18n.set_language(code)
        check(i18n.tr("Descobrir") == catalogs[code]["Descobrir"], f"{code}: tr('Descobrir')")
        check(i18n.tr("Pronto") == catalogs[code]["Pronto"], f"{code}: tr('Pronto')")
        check(i18n.tr("Texto que não existe") == "Texto que não existe", f"{code}: fallback texto original")
    i18n.set_language("pt")
    check(i18n.tr("Descobrir") == "Descobrir", "pt: texto-fonte sem alteração")
    check(status_label("done") == "Concluído", "status_label pt")
    i18n.set_language("en")
    check(status_label("done") == "Completed", "status_label en (done)")
    check(status_label("converting", "Convertendo…") == "Converting…", "status_label en (texto da tarefa)")
    check(status_label("downloading", "Baixando") == "Downloading", "status_label en (Baixando)")
    i18n.set_language("pt")


def test_primeira_execucao(tmp: Path) -> None:
    print("== primeira execução / persistência ==")
    path = tmp / "first" / "config.json"
    cfg = Config(path)
    check(cfg["language"] == "", "config novo começa com idioma vazio")
    lang = entry.init_language(cfg)
    check(lang in i18n.SUPPORTED, f"idioma detectado e aplicado na 1ª execução: {lang}")
    check(i18n.get_language() == lang, "i18n ativo após init_language")
    check(path.exists(), "config.json gravado na 1ª execução")
    again = Config(path)
    check(again["language"] == lang, "idioma salvo é lido na execução seguinte")
    check(entry.init_language(again) == lang, "execuções seguintes mantêm o idioma salvo")


def test_settings_dialog(tmp: Path) -> None:
    print("== SettingsDialog: combo de idioma ==")
    i18n.set_language("pt")
    path = tmp / "settings" / "config.json"
    cfg = Config(path)
    cfg["language"] = "pt"
    cfg.save()
    dlg = SettingsDialog(cfg)
    check(dlg.lang.count() == len(i18n.LANGUAGES), "combo Idioma tem 6 opções")
    codes = [dlg.lang.itemData(i) for i in range(dlg.lang.count())]
    names = [dlg.lang.itemText(i) for i in range(dlg.lang.count())]
    check(codes == [c for c, _ in i18n.LANGUAGES], f"códigos do combo: {codes}")
    check(names == [n for _, n in i18n.LANGUAGES], f"nomes nativos no combo: {names}")
    check(dlg.lang.currentData() == "pt", "combo inicia no idioma atual")
    dlg.lang.setCurrentIndex(dlg.lang.findData("fr"))
    dlg._save()
    check(dlg.result() == QDialog.DialogCode.Accepted, "diálogo aceito ao salvar")
    check(cfg["language"] == "fr", "config em memória atualizado para fr")
    check(Config(path)["language"] == "fr", "config.json salvo com fr")
    dlg.deleteLater()
    i18n.set_language("pt")


def test_ui_troca_idioma(tmp: Path) -> None:
    print("== interface: troca de idioma em tempo real ==")
    app = QApplication.instance() or QApplication(sys.argv)
    i18n.set_language("pt")
    path = tmp / "ui" / "config.json"
    cfg = Config(path)
    cfg["language"] = "pt"
    cfg["auto_start"] = False
    cfg.save()
    db = Database(tmp / "ui" / "library.db")
    bridge = DummyBridge()
    win = MainWindow(cfg, db, bridge)
    try:
        check("Arquivo" in _menu_texts(win) and "Ferramentas" in _menu_texts(win), f"menus pt: {_menu_texts(win)}")
        check(win.sb_label.text() == "Pronto", f"status pt: {win.sb_label.text()!r}")
        check(win.nav_buttons["downloads"].text() == "Downloads", "aba Downloads pt")
        yt: YouTubePage = win.youtube_page
        check(yt.nav_buttons["discover"].text() == "Descobrir", "YouTube pt: Descobrir")
        check(yt.header_title.text() == "Início", "YouTube pt: título Início")
        check(yt.chip_buttons["all"].text() == "Tudo", "YouTube pt: chip Tudo")
        check(yt.filter_btn.text() == "Filtrar", "YouTube pt: Filtrar")
        check(yt.search_edit.placeholderText() == "Buscar vídeos, canais, playlists…", "YouTube pt: placeholder busca")

        win._apply_language("en")
        app.processEvents()
        check(i18n.get_language() == "en", "i18n ativo = en")
        check(cfg["language"] == "en", "config em memória = en")
        check(Config(path)["language"] == "en", "config.json salvo = en")
        menus = _menu_texts(win)
        check("File" in menus and "Tools" in menus, f"menus en: {menus}")
        check(win.sb_label.text() == "Ready", f"status en: {win.sb_label.text()!r}")
        yt = win.youtube_page
        check(yt.nav_buttons["discover"].text() == "Discover", "YouTube en: Discover")
        check(yt.nav_buttons["library"].text() == "Library", "YouTube en: Library")
        check(yt.header_title.text() == "Home", "YouTube en: título Home")
        check(yt.chip_buttons["all"].text() == "All", "YouTube en: chip All")
        check(yt.filter_btn.text() == "Filter", "YouTube en: Filter")
        check(yt.search_edit.placeholderText() == "Search videos, channels, playlists…", "YouTube en: placeholder busca")
        check(yt.tab_buttons["favorites"].toolTip() == "Favorites", "YouTube en: tooltip Favorites")
        check(yt.hamburger.toolTip() == "Collapse menu", "YouTube en: tooltip menu lateral")
        check(yt.settings_requested is not None, "sinais do YouTube reconectados")

        win._apply_language("es")
        app.processEvents()
        check(Config(path)["language"] == "es", "config.json salvo = es")
        check("Archivo" in _menu_texts(win), f"menus es: {_menu_texts(win)}")
        check(win.sb_label.text() == "Listo", f"status es: {win.sb_label.text()!r}")
        check(win.youtube_page.nav_buttons["discover"].text() == "Descubrir", "YouTube es: Descubrir")
        check(win.youtube_page.header_title.text() == "Inicio", "YouTube es: título Inicio")
        check(win.youtube_page.chip_buttons["all"].text() == "Todo", "YouTube es: chip Todo")

        expected_menus = {"en": ["File", "Downloads", "Tools"], "es": ["Archivo", "Descargas", "Herramientas"],
                          "fr": ["Fichier", "Téléchargements", "Outils"], "de": ["Datei", "Downloads", "Werkzeuge"],
                          "it": ["File", "Download", "Strumenti"]}
        for code in ("fr", "de", "it"):
            win._apply_language(code)
            app.processEvents()
            check(Config(path)["language"] == code and i18n.get_language() == code, f"troca ao vivo para {code}")
            check(_menu_texts(win)[-3:] == expected_menus[code], f"menus reconstruídos em {code}: {_menu_texts(win)[-3:]}")
        win._apply_language("pt")
        app.processEvents()
        check(Config(path)["language"] == "pt", "volta para pt e salva")
        check(win.sb_label.text() == "Pronto", "status volta a Pronto")
    finally:
        win.close()
        app.processEvents()


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    assert app is not None
    tmp = Path(tempfile.mkdtemp(prefix="shark3_i18n_"))
    try:
        test_catalogos()
        test_primeira_execucao(tmp)
        test_settings_dialog(tmp)
        test_ui_troca_idioma(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print()
    if FAILS:
        print(f"RESULTADO: {len(FAILS)} FALHA(S): {FAILS}")
        return 1
    print("RESULTADO: TUDO OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
