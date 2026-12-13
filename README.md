# CampeANATO - Sorteador e Painel (Python)

Versão em **Python + PyQt5** do sorteador de temas/números e do painel de ranking do CampeANATO.

## Requisitos

- Python 3.8 ou superior
- PyQt5

## Como rodar

- **Windows:** execute `CampeANATO-Python\rodar.bat`
- **Linux:** execute `CampeANATO-Python/rodar.sh`
- **Manual:**

  ```bash
  pip install -r CampeANATO-Python/requirements.txt
  python CampeANATO-Python/sorteador.py
  ```

Ao abrir, o projetor vai para a segunda tela (se houver) e o painel fica na tela principal.

## Estrutura

- `CampeANATO-Python/`
  - `sorteador.py` — aplicativo (projetor + painel)
  - `TOPICOS/`, `NUMEROS/`, `FUNDO/` — imagens
  - `SONS/` — áudios
  - `rodar.bat`, `rodar.sh` — atalhos para executar
  - `requirements.txt` — dependências
  - `nomes_tipos.txt` — nomes opcionais dos temas

Os arquivos `progresso.txt`, `ranking.txt` e `_som_mudo.txt` são criados/atualizados automaticamente durante o uso.

## Versão original (HTA)

A versão antiga em HTA (Windows) foi preservada na branch
[`original-hta`](https://github.com/Rafael-Behling/Sorteador-Medicina-UFFS---Chapeco/tree/original-hta)
e na tag
[`v1.0-hta`](https://github.com/Rafael-Behling/Sorteador-Medicina-UFFS---Chapeco/tree/v1.0-hta).
