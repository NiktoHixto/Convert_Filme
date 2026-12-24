# Convert Filmes

Aplicacao desktop para localizar arquivos MKV e convertê-los para MP4 sob comando do usuario. A conversao copia os fluxos de audio e video com FFmpeg, sem recodificacao.

## Recursos

- Seleciona uma pasta de origem pela janela nativa do Windows e procura arquivos `.mkv` nas subpastas.
- Atualiza a lista manualmente; apenas listar arquivos nunca inicia uma conversao.
- Usa `Filmes_Corrigidos` na raiz da origem como destino padrao, ou permite selecionar outra pasta.
- Salva todos os MP4 diretamente na raiz do destino e diferencia nomes que resultariam no mesmo MP4.
- Exibe os estados **Na fila**, **Processando**, **Concluido** e **Erro**, com progresso individual quando o `ffprobe` esta disponivel.
- Permite parar com seguranca: o arquivo atual termina e os seguintes permanecem na fila.
- Registra atividade e erros na interface, continua apos falhas individuais e permite tentar erros novamente.
- Lembra as ultimas pastas utilizadas. Configuracoes ficam em `settings.json` no diretorio de configuracao do usuario.
- Mostra um alerta animado com o GIF de `midia/hello-lizard.gif` ao terminar todas as conversoes, com as quantidades concluidas e com erro.

## Requisitos

- Windows 10/11.
- Python 3.10 ou superior.
- FFmpeg instalado e `ffmpeg` disponivel no `PATH`. `ffprobe` e usado para estimar o progresso, quando instalado junto do FFmpeg.
- Dependencias Python listadas em `requirements.txt` (PySide6).

## Instalacao e execucao

Para executar pela primeira vez, basta abrir `Start.bat`. Ele cria o ambiente `venv` se necessario, instala o PySide6 e inicia a interface sem deixar uma janela de terminal aberta. A instalacao inicial requer conexao com a internet.

Opcionalmente, a preparacao pode ser feita manualmente:

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\pythonw.exe .\convertFilme.py
```

Para verificar se Python, PySide6 e FFmpeg estao configurados sem abrir a interface, execute `Start.bat --check`. Se FFmpeg nao estiver no `PATH`, a interface ainda abre, mas a conversao fica indisponivel.

## Testes

Rode os testes de busca, organizacao de pastas, interface, persistencia e worker:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests
```

## Conversao

O comando utilizado e equivalente a `ffmpeg -i entrada.mkv -c:v copy -c:a copy saida.mp4`. Alguns codecs de audio ou video nao sao suportados pelo contêiner MP4; nesses casos o FFmpeg reporta o erro na atividade e os outros arquivos continuam sendo processados.
