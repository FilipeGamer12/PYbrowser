from __future__ import annotations

from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from typing import List, Optional
from urllib.parse import quote_plus, urljoin, urlparse
from urllib.request import Request, urlopen
import re
import webbrowser
import urllib.request
import urllib.error


@dataclass
class SearchResult:
    index: int
    title: str
    url: str
    snippet: str = ""


class _DuckDuckGoParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results: List[dict] = []
        self._in_result_link = False
        self._current_href: Optional[str] = None
        self._current_title_parts: List[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag == "a":
            cls = attrs.get("class", "")
            href = attrs.get("href", "")
            if "result__a" in cls:
                self._in_result_link = True
                self._current_href = href
                self._current_title_parts = []

    def handle_endtag(self, tag):
        if tag == "a" and self._in_result_link:
            title = re.sub(r"\s+", " ", "".join(self._current_title_parts)).strip()
            href = (self._current_href or "").strip()

            if title and href:
                self.results.append({"title": title, "url": href})

            self._in_result_link = False
            self._current_href = None
            self._current_title_parts = []

    def handle_data(self, data):
        if self._in_result_link:
            self._current_title_parts.append(data)


class _ReadableTextParser(HTMLParser):
    """
    Extrator de texto com limpeza pesada para páginas comuns e, especialmente,
    Wikipédia.
    """

    BLOCK_TAGS = {
        "p", "div", "section", "article", "blockquote", "main",
        "footer", "header", "aside", "tr", "ul", "ol", "table"
    }
    HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
    IGNORE_TAGS = {"script", "style", "noscript", "svg", "math", "iframe", "form"}

    def __init__(self, source_url: str):
        super().__init__()
        self.source_url = source_url
        self.is_wiki = "wikipedia.org" in urlparse(source_url).netloc.lower()

        self.blocks: List[str] = []
        self._buffer: List[str] = []
        self._skip_depth = 0
        self._current_heading_level: Optional[int] = None
        self._current_li = False
        self._capture_allowed = True

    def _flush_buffer(self, prefix: str = ""):
        text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
        self._buffer = []
        if text:
            self.blocks.append(f"{prefix}{text}")

    def _flush_heading(self):
        if self._current_heading_level is None:
            return
        level = max(1, min(6, self._current_heading_level))
        self._flush_buffer(prefix=("#" * level) + " ")
        self.blocks.append("")
        self._current_heading_level = None

    def _flush_list_item(self):
        if self._current_li:
            self._flush_buffer(prefix="- ")
            self._current_li = False

    def _should_ignore_text(self, text: str) -> bool:
        t = re.sub(r"\s+", " ", text).strip()
        if not t:
            return True

        # Ruído clássico da Wikipédia
        noise_exact = {
            "Ir para o conteúdo",
            "Busca",
            "Editar hiperligações",
            "Origem: Wikipédia, a enciclopédia livre.",
            "Adicionar tópico",
            "Ler",
            "Editar",
            "Editar código-fonte",
        }
        if t in noise_exact:
            return True

        # Itens de rodapé/estrutura que normalmente não interessam na exportação
        if t.startswith("Esta página foi editada pela última vez"):
            return True
        if t.startswith("A página foi renderizada com Parsoid"):
            return True
        if t.startswith("Este texto é disponibilizado nos termos da licença"):
            return True
        if t.startswith("Obtida de "):
            return True
        if t.startswith("Categoria:"):
            return True
        if t.startswith("Categorias ocultas:"):
            return True
        if t.startswith("Ver artigo principal:"):
            return True
        if t.startswith("Ver artigos principais:"):
            return True
        if t.startswith("Ver também:"):
            return True
        if t.startswith("Ver notas:"):
            return True
        if t.startswith("Ver referências:"):
            return True

        # Títulos/labels de seções finais que geralmente poluem a leitura
        if t in {"Notas", "Referências", "Bibliografia", "Ligações externas", "Categoria", "Categorias ocultas"}:
            return True

        return False

    def _finalize_current_block(self):
        self._flush_heading()
        self._flush_list_item()
        self._flush_buffer()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        if tag in self.IGNORE_TAGS:
            self._skip_depth += 1
            return

        if self._skip_depth > 0:
            return

        if self.is_wiki:
            cls = attrs.get("class", "").lower()
            elem_id = attrs.get("id", "").lower()

            # Ignora áreas de navegação, rodapés, metadados e caixas laterais
            if any(k in cls for k in [
                "navbox", "metadata", "mw-references", "reference", "portalbox",
                "catlinks", "sidebar", "infobox", "ambox", "hatnote", "shortdescription"
            ]):
                self._skip_depth += 1
                return

            if elem_id in {"mw-navigation", "mw-head", "mw-panel", "footer"}:
                self._skip_depth += 1
                return

        if tag in self.HEADING_TAGS:
            self._finalize_current_block()
            self._current_heading_level = int(tag[1])
            return

        if tag == "li":
            self._finalize_current_block()
            self._current_li = True
            return

        if tag == "br":
            self._flush_buffer()
            return

        if tag in self.BLOCK_TAGS:
            self._finalize_current_block()
            return

    def handle_endtag(self, tag):
        if tag in self.IGNORE_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return

        if self._skip_depth > 0:
            if self.is_wiki:
                # decrementa só quando saímos de blocos ignorados
                self._skip_depth -= 1
            return

        if tag in self.HEADING_TAGS:
            self._finalize_current_block()
            return

        if tag == "li":
            self._finalize_current_block()
            return

        if tag in self.BLOCK_TAGS:
            self._finalize_current_block()
            return

    def handle_data(self, data):
        if self._skip_depth > 0:
            return

        text = unescape(re.sub(r"\s+", " ", data))

        # Remove lixo recorrente antes de acumular
        if self._should_ignore_text(text):
            return

        cleaned = text.strip()
        if cleaned:
            self._buffer.append(cleaned + " ")

    def get_text(self) -> str:
        self._finalize_current_block()

        text = "\n".join(self.blocks)

        # Corte final de seções típicas da Wikipédia, caso escapem como texto
        cut_markers = [
            "\n## Referências",
            "\n## Bibliografia",
            "\n## Ligações externas",
            "\n## Notas",
            "\n## Ver também",
            "\n## Categorias",
        ]
        for marker in cut_markers:
            pos = text.find(marker)
            if pos != -1:
                text = text[:pos]
                break

        # Limpeza geral
        lines = []
        last_blank = False
        for raw_line in text.splitlines():
            line = re.sub(r"[ \t]+", " ", raw_line).strip()

            if not line:
                if not last_blank:
                    lines.append("")
                last_blank = True
                continue

            last_blank = False

            # remove bullets de idioma / navegação que ainda possam sobrar
            if self.is_wiki and re.fullmatch(r"[-•]\s+.+", line):
                # mantém bullets de conteúdo, mas corta listas gigantes de idiomas
                if len(line) > 35 and any(ch.islower() for ch in line):
                    pass

            lines.append(line)

        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+\n", "\n", text).strip()

        return text


class TerminalSearchBrowser:
    DEFAULT_SEARCH_LANGUAGE = "pt-BR"

    def __init__(
        self,
        max_results: int = 5,
        user_agent: str = None,
        default_search_language: str = DEFAULT_SEARCH_LANGUAGE,
    ):
        self.max_results = max_results
        self.user_agent = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.default_search_language = default_search_language
        self.last_results: List[SearchResult] = []

    # ---------- métodos privados ----------
    def _ddg_locale(self, language: Optional[str] = None) -> str:
        lang = (language or self.default_search_language or "pt-BR").strip().lower()
        aliases = {
            "pt-br": "br-pt", "pt_br": "br-pt", "pt": "br-pt",
            "pt-pt": "pt-pt", "pt_pt": "pt-pt",
            "en-us": "us-en", "en_us": "us-en", "en": "us-en",
            "en-gb": "uk-en", "en_gb": "uk-en",
            "es-es": "es-es", "es_es": "es-es",
            "fr-fr": "fr-fr", "fr_fr": "fr-fr",
            "it-it": "it-it", "it_it": "it-it",
            "de-de": "de-de", "de_de": "de-de",
        }
        return aliases.get(lang, lang if "-" in lang else "br-pt")

    def _fetch_html(self, url: str):
        """
        Baixa o HTML de uma URL.
        Retorna uma tupla (html: str, final_url: str) para que o export_text
        possa usar a URL real após redirecionamentos.
        """
        req = Request(url, headers={"User-Agent": self.user_agent})
        with urlopen(req, timeout=20) as response:
            final_url = response.geturl()
            charset = response.headers.get_content_charset() or "utf-8"
            data = response.read()
        return data.decode(charset, errors="replace"), final_url

    def _looks_like_url(self, text: str) -> bool:
        text = text.strip()
        if not text:
            return False
        parsed = urlparse(text)
        if parsed.scheme in {"http", "https", "ftp"} and parsed.netloc:
            return True
        if " " not in text and "." in text and not text.startswith(("search ", "buscar ")):
            return True
        return False

    def _normalize_url(self, text: str) -> str:
        text = text.strip()
        parsed = urlparse(text)
        if parsed.scheme in {"http", "https", "ftp"}:
            return text
        return "https://" + text

    # ---------- métodos públicos ----------
    def open_in_default_browser(self, url: str) -> bool:
        return webbrowser.open(self._normalize_url(url), new=2)

    def search(self, term: str, language: Optional[str] = None) -> List[SearchResult]:
        term = term.strip()
        if not term:
            raise ValueError("Termo de pesquisa vazio.")

        ddg_locale = self._ddg_locale(language)
        search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(term)}&kl={quote_plus(ddg_locale)}"

        # search só precisa do HTML, ignora a final_url
        html, _ = self._fetch_html(search_url)

        parser = _DuckDuckGoParser()
        parser.feed(html)

        results: List[SearchResult] = []
        for i, item in enumerate(parser.results[: self.max_results], start=1):
            results.append(
                SearchResult(
                    index=i,
                    title=item["title"],
                    url=urljoin("https://duckduckgo.com", item["url"]),
                    snippet="",
                )
            )

        self.last_results = results
        return results

    def select_result(self, index: int) -> SearchResult:
        if not self.last_results:
            raise IndexError("Não há resultados anteriores.")
        if index < 1 or index > len(self.last_results):
            raise IndexError(f"Índice fora do intervalo: 1..{len(self.last_results)}")
        return self.last_results[index - 1]

    def export_text(self, url: str, path: Optional[str] = None) -> str:
        """
        Exporta conteúdo textual limpo da página.
        Utiliza a URL real após redirecionamentos (importante para páginas da
        Wikipédia acessadas via DuckDuckGo).
        """
        url = self._normalize_url(url)
        html, final_url = self._fetch_html(url)

        # Para que o parser aplique as regras corretas (ex: Wikipédia),
        # usamos a URL final depois do redirecionamento.
        parser = _ReadableTextParser(final_url)
        parser.feed(html)
        text = parser.get_text()

        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

        return text

    def submit(self, text: str, language: Optional[str] = None):
        text = text.strip()
        if not text:
            return []

        if self._looks_like_url(text):
            return self.open_in_default_browser(text)

        return self.search(text, language=language)

    def run(self):
        print("Digite um link ou termo de pesquisa.")
        print("Comandos: 'exit' para sair, ou um número para selecionar resultado.\n")

        while True:
            try:
                text = input("Pesquisar > ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nSaindo.")
                break

            if not text:
                continue

            lowered = text.lower()

            if lowered in {"exit", "quit", "q"}:
                break

            if text.isdigit():
                try:
                    result = self.select_result(int(text))
                    print(f"\nSelecionado [{result.index}] {result.title}")
                    print(result.url)
                    print()
                except Exception as e:
                    print(f"Erro: {e}")
                continue

            try:
                result = self.submit(text, language=self.default_search_language)

                if isinstance(result, bool):
                    print("Link aberto no navegador padrão.\n" if result else "Não foi possível abrir o link.\n")
                    continue

                if not result:
                    print("Nenhum resultado encontrado.\n")
                    continue

                print()
                for item in result:
                    print(f"[{item.index}] {item.title}")
                    print(f"    {item.url}")
                print()

            except Exception as e:
                print(f"Erro: {e}\n")


if __name__ == "__main__":
    app = TerminalSearchBrowser(max_results=5)
    app.run()