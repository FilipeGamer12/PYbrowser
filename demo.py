# Demonstração completa de uso do PYbrowser.

# Este arquivo mostra como integrar o PYbrowser de várias formas:
# 1. Instanciação da classe
# 2. Pesquisa por termo
# 3. Abertura de URL no navegador padrão
# 4. Seleção de resultado por índice
# 5. Exportação de texto limpo de páginas
# 6. Uso do método submit() com URL e com termo
# 7. Uso interativo no estilo terminal
# 8. Integração com outro código Python
# 9. Adaptação para versões que suportem parâmetro de idioma

# Dependendo da sua versão do PYbrowser, este script tenta importar:
# - PYbrowser_ptbr.py
# - PYbrowser.py

# Se houver diferenças pequenas na assinatura de métodos, o script detecta
# e contorna isso de forma segura.


from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any, Optional


def import_browser_class():
    """
    Tenta importar TerminalSearchBrowser da versão ajustada primeiro.
    """
    try:
        from PYbrowser_ptbr import TerminalSearchBrowser  # type: ignore
        return TerminalSearchBrowser
    except Exception:
        pass

    try:
        from PYbrowser import TerminalSearchBrowser  # type: ignore
        return TerminalSearchBrowser
    except Exception as exc:
        raise ImportError(
            "Não foi possível importar TerminalSearchBrowser de PYbrowser_ptbr nem de PYbrowser."
        ) from exc


TerminalSearchBrowser = import_browser_class()


def call_search(browser: Any, term: str, preferred_language: str = "pt-BR"):
    """
    Chama search() de forma compatível com versões que:
    - aceitam apenas search(term)
    - aceitam search(term, language=...)
    - aceitam search(term, lang=...)
    """
    sig = inspect.signature(browser.search)
    params = sig.parameters

    if "language" in params:
        return browser.search(term, language=preferred_language)
    if "lang" in params:
        return browser.search(term, lang=preferred_language)

    return browser.search(term)


def safe_print_results(results):
    if not results:
        print("Nenhum resultado encontrado.")
        return

    for item in results:
        print(f"[{item.index}] {item.title}")
        print(f"    {item.url}")
        if getattr(item, "snippet", ""):
            print(f"    {item.snippet}")
        print()


def demo_instantiation():
    print("=" * 80)
    print("1) Instanciação da classe")
    print("=" * 80)

    browser = TerminalSearchBrowser(max_results=5)
    print("Instância criada com sucesso.")
    print(f"Classe: {browser.__class__.__name__}")
    print()
    return browser


def demo_search(browser):
    print("=" * 80)
    print("2) Pesquisa por termo")
    print("=" * 80)

    term = "python wikipedia"
    print(f"Buscando por: {term!r}")
    results = call_search(browser, term, preferred_language="pt-BR")
    safe_print_results(results)
    return results


def demo_select_result(browser, results):
    print("=" * 80)
    print("3) Seleção de resultado")
    print("=" * 80)

    if not results:
        print("Sem resultados para selecionar.")
        return

    try:
        selected = browser.select_result(1)
        print(f"Selecionado [{selected.index}] {selected.title}")
        print(selected.url)
        print()
    except Exception as exc:
        print(f"Falha ao selecionar resultado: {exc}")


def demo_open_url(browser):
    print("=" * 80)
    print("4) Abertura de URL no navegador padrão")
    print("=" * 80)

    url = "https://www.wikipedia.org"
    print(f"Tentando abrir: {url}")
    try:
        ok = browser.open_in_default_browser(url)
        print("Link aberto." if ok else "Não foi possível abrir o link.")
    except Exception as exc:
        print(f"Falha ao abrir URL: {exc}")
    print()


def demo_submit(browser):
    print("=" * 80)
    print("5) Uso do submit()")
    print("=" * 80)

    tests = [
        "https://www.wikipedia.org",
        "python linguagem de programação",
    ]

    for text in tests:
        print(f"Entrada: {text!r}")
        try:
            result = browser.submit(text)
            if isinstance(result, bool):
                print("Resultado: navegador aberto." if result else "Resultado: falha ao abrir navegador.")
            else:
                print("Resultado: lista de buscas")
                safe_print_results(result)
        except Exception as exc:
            print(f"Falha no submit(): {exc}")
        print()


def demo_export_text(browser):
    print("=" * 80)
    print("6) Exportação de texto limpo")
    print("=" * 80)

    url = "https://pt.wikipedia.org/wiki/Python"
    output_file = Path("python_wikipedia.txt")

    try:
        text = browser.export_text(url, path=str(output_file))
        print(f"Texto exportado para: {output_file.resolve()}")
        print()
        print("Prévia do conteúdo exportado:")
        print("-" * 80)
        print(text[:2000])
        print("-" * 80)
        print()
    except Exception as exc:
        print(f"Falha ao exportar texto: {exc}")


def demo_integration_example():
    print("=" * 80)
    print("7) Integração com outro código Python")
    print("=" * 80)

    browser = TerminalSearchBrowser(max_results=3)

    query = "inteligência artificial"
    print(f"Executando busca automatizada: {query!r}")

    try:
        results = call_search(browser, query, preferred_language="pt-BR")
        if results:
            first = results[0]
            print(f"Primeiro resultado: {first.title}")
            print(f"URL: {first.url}")

            # Exemplo de reaproveitamento do método export_text
            try:
                texto = browser.export_text(first.url)
                print()
                print("Trecho do texto extraído do primeiro resultado:")
                print(texto[:1000])
            except Exception as exc:
                print(f"Não foi possível extrair texto do primeiro resultado: {exc}")
        else:
            print("A busca não retornou resultados.")
    except Exception as exc:
        print(f"Falha na integração automatizada: {exc}")

    print()


def demo_language_override_if_supported():
    print("=" * 80)
    print("8) Detecção de suporte a idioma")
    print("=" * 80)

    browser = TerminalSearchBrowser(max_results=3)

    sig = inspect.signature(browser.search)
    print(f"Assinatura de search(): {sig}")

    if "language" in sig.parameters:
        print("Esta versão aceita language=...")
        try:
            results = browser.search("python", language="en-US")
            safe_print_results(results)
        except Exception as exc:
            print(f"Falha na busca com idioma: {exc}")
    elif "lang" in sig.parameters:
        print("Esta versão aceita lang=...")
        try:
            results = browser.search("python", lang="en-US")
            safe_print_results(results)
        except Exception as exc:
            print(f"Falha na busca com idioma: {exc}")
    else:
        print("Esta versão não expõe parâmetro explícito de idioma; o padrão será usado internamente.")
    print()


def demo_interactive_mode_hint():
    print("=" * 80)
    print("9) Modo interativo")
    print("=" * 80)
    print("Para usar o terminal interativo, descomente a linha abaixo:")
    print("# TerminalSearchBrowser(max_results=5).run()")
    print()


def main():
    print("\nDEMONSTRAÇÃO COMPLETA DO PYBROWSER\n")
    browser = demo_instantiation()
    results = demo_search(browser)
    demo_select_result(browser, results)
    demo_open_url(browser)
    demo_submit(browser)
    demo_export_text(browser)
    demo_integration_example()
    demo_language_override_if_supported()
    demo_interactive_mode_hint()

    print("=" * 80)
    print("Fim da demonstração.")
    print("=" * 80)
    print()
    print("Se quiser, você pode transformar este arquivo em um menu real de demonstração,")
    print("com opções digitáveis para executar cada integração separadamente.")


if __name__ == "__main__":
    main()