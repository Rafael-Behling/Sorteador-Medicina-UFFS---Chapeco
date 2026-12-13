# CampeANATO - Sorteador e Painel

Sistema de sorteios e controle de ranking do CampeANATO, com duas versões:

- **Python + PyQt5** (`CampeANATO-Python/`) — projetor e painel no mesmo aplicativo, roda no Windows e no Linux.
- **HTA** (`Sorteador.hta` e `Painel.hta`) — versão original, exclusiva para Windows.

## Versão em Python (PyQt5)

### Requisitos
- Python 3.8 ou superior
- PyQt5

### Como rodar
- **Windows:** execute `CampeANATO-Python\rodar.bat`
- **Linux:** execute `CampeANATO-Python/rodar.sh`
- **Manual:**
  ```bash
  pip install -r CampeANATO-Python/requirements.txt
  python CampeANATO-Python/sorteador.py
  ```

Ao abrir, o projetor vai para a segunda tela (se houver) e o painel fica na tela principal.

Os arquivos `progresso.txt` (sorteios já feitos), `ranking.txt` (grupos e pontos) e `_som_mudo.txt` são criados/atualizados automaticamente dentro de `CampeANATO-Python/`.

## Versão original (HTA)

Feita para Windows, iniciada por `Iniciar.bat`. Mantida como referência/alternativa.

## Estrutura

- `CampeANATO-Python/` — versão em Python
  - `sorteador.py` — aplicativo (projetor + painel)
  - `TOPICOS/`, `NUMEROS/`, `FUNDO/` — imagens
  - `SONS/` — áudios
  - `rodar.bat`, `rodar.sh` — atalhos para executar
  - `requirements.txt` — dependências
- `Sorteador.hta` — tela do projetor (versão original)
- `Painel.hta` — painel de controle (versão original)
- `SONS/` — áudios da versão HTA
- `playsound.exe` — helper de áudio da versão HTA
- `TOPICOS/`, `NUMEROS/`, `FUNDO/` — imagens da versão HTA
