# Convert Filmes

Programa que monitora uma pasta de filmes e cria arquivos `.mp4` a partir dos vídeos `.mkv` encontrados.

## Como funciona

- Monitora a pasta `Desktop/Filmes pai` e suas subpastas, verificando novos arquivos a cada 5 segundos.
- Salva os arquivos convertidos em `Desktop/Filmes pai/Filmes_Corrigidos`.
- Simplifica os nomes dos arquivos, removendo informações comuns de qualidade e codec.
- Mostra os resultados em uma janela centralizada com uma lista e botão **OK**. A janela não interrompe o monitoramento.
- Arquivos com falha são tentados novamente nas verificações seguintes.

O FFmpeg copia os fluxos de vídeo e áudio para o contêiner MP4; não recodifica o conteúdo.

## Requisitos

- Windows e Python instalado.
- FFmpeg instalado e disponível no `PATH`.
- A pasta `Desktop/Filmes pai` deve existir.

## Como executar

No terminal, na pasta do projeto, execute:

```text
py convertFilme.py
```

Para parar, pressione `Ctrl+C` ou crie o arquivo `stop_convertFilme.txt` na pasta do projeto. O programa remove esse arquivo ao encerrar.
