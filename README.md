# 📔 WorklogAI

App **local** para anotar o que você faz no dia a dia e, no fim do mês (ou em
qualquer período), gerar um relatório organizado com a ajuda do **Google
Gemini**.

As entradas ficam salvas **somente na sua máquina**, em arquivos JSON (um por
mês) na pasta `data/`. Nada é enviado para fora, exceto o texto das anotações
que você escolhe incluir num relatório — esse texto vai para a API do Gemini
apenas no momento em que você clica em "Gerar relatório".

## ⚡ Jeito mais fácil: o executável (Windows)

**[⬇️ Baixar a última versão (Releases)](https://github.com/roberval1994/WorklogAI/releases/latest)**

Baixe o `WorklogAI.exe`, coloque-o numa pasta de sua preferência e dê **dois
cliques**. Não precisa ter Python instalado.

1. Dê dois cliques em `WorklogAI.exe`. O navegador abre sozinho em
   `http://127.0.0.1:5000`.
2. Na seção **⚙️ Configuração**, cole a **sua** chave do Gemini e clique em
   **Salvar chave** (só na primeira vez).
3. Comece a anotar e, quando quiser, gere o relatório.

> A chave e as anotações ficam em arquivos (`config.json`, `data/`, `logs/`)
> criados **na mesma pasta do `.exe`**, apenas na sua máquina.

## 🔑 A chave do Gemini é sua

Cada pessoa usa a **própria** chave — o projeto **não** vem com nenhuma chave
embutida. Crie a sua, gratuita, em: https://aistudio.google.com/apikey

Você pode informá-la de três formas (nesta ordem de prioridade):

1. **Variável de ambiente** `GEMINI_API_KEY` (tem prioridade sobre tudo).
2. Pela **tela de Configuração** do app — fica salva em `config.json`.
3. Num arquivo **`.env`** ao lado do app (veja `.env.example`).

## ✨ Recursos

- **Enviar entrada:** salva o texto com data e hora automáticas.
- **Listar entradas** do mês escolhido, com botão **Excluir** em cada uma.
- **Gerar relatório** por mês (padrão: mês atual) ou por período, agrupando as
  atividades por tema.
- Botões para **copiar** e **baixar em PDF** o relatório gerado.
- **Configuração da chave** pela própria interface, sem editar arquivos.
- **Log de diagnóstico** em `/log` com o histórico de gerações.
- **Vários diários** isolados (trabalho, faculdade, projetos), com troca pelo
  seletor do topo e abertura no último editado.
- **Backup automático** em `Documentos\WorklogAI\backup`. Numa instalação nova,
  o app detecta o backup e oferece carregá-lo. Também dá para exportar/importar
  em `.zip` ou **adicionar diários a partir de uma pasta** do computador.

## 🐍 Rodar a partir do código (opcional)

Pré-requisitos: **Python 3.10+**.

```powershell
# 1. (recomendado) ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. dependências
pip install -r requirements.txt

# 3. rodar
python app.py
```

Depois acesse http://127.0.0.1:5000. No Windows, também há o atalho
`iniciar.bat` (duplo clique).

## 🛠️ Gerar o executável você mesmo

```powershell
pip install -r requirements.txt pyinstaller
python build_exe.py
```

O `WorklogAI.exe` é gerado na pasta `executavel/`.

## 🧩 Estrutura

```
WorklogAI/
├── app.py            # servidor Flask e rotas da API
├── gemini.py         # cliente da API Gemini (REST)
├── storage.py        # leitura/escrita das entradas em JSON por mês
├── settings.py       # chave/modelo (ambiente > config.json > .env)
├── paths.py          # resolve os caminhos (script ou .exe)
├── config.py         # carrega o .env automaticamente
├── logger.py         # log em Markdown das gerações de relatório
├── build_exe.py      # gera o WorklogAI.exe com PyInstaller
├── iniciar.bat       # atalho para rodar com duplo clique (Windows)
├── templates/
│   └── index.html    # interface web
├── requirements.txt
├── .env.example      # modelo opcional de configuração
└── README.md
```

## 🔒 Privacidade

`config.json` (sua chave), `data/` (anotações), `logs/` e `.env` **não** são
versionados pelo Git. Quem baixar o projeto recebe só o código, nunca seus
dados nem sua chave.
