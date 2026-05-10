# **PYbrowser**

Um navegador/terminal de busca em Python com foco em:

- pesquisa na DuckDuckGo em modo HTML
- abertura de URLs no navegador padrão
- extração de texto limpo de páginas
- tratamento especial para páginas da Wikipédia
- priorização de resultados em português brasileiro por padrão

## Visão geral

O `PYbrowser` é um utilitário simples em linha de comando para pesquisar termos, abrir links e exportar o conteúdo textual de páginas web.
Ele foi pensado para funcionar bem em ambientes leves, com dependências mínimas e sem interface gráfica.

### Principais recursos

- pesquisa web via DuckDuckGo HTML
- seleção de resultados pelo número
- abertura de links diretamente no navegador padrão
- exportação de texto limpo de páginas
- higienização mais agressiva do conteúdo da Wikipédia
- suporte a idioma preferencial, com `pt-BR` como padrão

## Requisitos

- Python 3.10 ou superior
- acesso à internet

## Instalação

Clone o repositório e execute o arquivo principal:

```bash
git clone https://github.com/seu-usuario/seu-repositorio.git
cd seu-repositorio
python PYbrowser.py
```
