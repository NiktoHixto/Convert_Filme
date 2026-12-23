import re
import subprocess
import time
import base64
from pathlib import Path


# ---------------- AVISOS ----------------


def exibir_confirmacao(texto):
    """Exibe uma janela separada e centralizada sem bloquear o processo principal."""
    try:
        texto_base64 = base64.b64encode(texto.encode("utf-8")).decode("ascii")
        script = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "Add-Type -AssemblyName System.Drawing;"
            f"$bytes=[Convert]::FromBase64String('{texto_base64}');"
            "$texto=[Text.Encoding]::UTF8.GetString($bytes);"
            "$janela=New-Object Windows.Forms.Form;"
            "$janela.Text='Conversao de filmes';"
            "$janela.StartPosition='CenterScreen';"
            "$janela.FormBorderStyle='FixedDialog';"
            "$janela.MaximizeBox=$false;$janela.MinimizeBox=$false;"
            "$janela.Width=620;$janela.Height=260;"
            "$janela.TopMost=$true;"
            "$lista=New-Object Windows.Forms.TextBox;"
            "$lista.Text=$texto;$lista.Multiline=$true;$lista.ReadOnly=$true;"
            "$lista.ScrollBars='Vertical';$lista.WordWrap=$true;"
            "$lista.Location=New-Object Drawing.Point(20,20);"
            "$lista.Size=New-Object Drawing.Size(560,150);"
            "$lista.Font=New-Object Drawing.Font('Segoe UI',10);"
            "$lista.BackColor=[Drawing.Color]::White;"
            "$janela.Controls.Add($lista);"
            "$ok=New-Object Windows.Forms.Button;"
            "$ok.Text='OK';$ok.Width=100;$ok.Height=32;"
            "$ok.Location=New-Object Drawing.Point(250,180);"
            "$ok.Add_Click({$janela.Close()});"
            "$janela.Controls.Add($ok);"
            "$janela.AcceptButton=$ok;"
            "$janela.ShowDialog() | Out-Null;"
        )
        subprocess.Popen(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-WindowStyle",
                "Hidden",
                "-Command",
                script,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, OSError):
        # Mantem o funcionamento no terminal caso o PowerShell nao esteja disponivel.
        print(texto)


def exibir_lista_resultados(resultados):
    """Mostra todos os resultados em uma lista simples e envia um unico alerta."""
    if not resultados:
        return

    linhas = [
        f"{nome} - ({resumo}) - Status: {status}"
        for nome, resumo, status in resultados
    ]
    print("\nResultados desta verificacao:")
    print("\n".join(linhas))
    exibir_confirmacao("\n".join(linhas))


def exibir_resultado(arquivo, concluido, destino=None, motivo=None):
    """Compatibilidade: agrega um resultado sem bloquear o processamento."""
    resumo = simplificar_nome(arquivo.name)
    status = "Concluido" if concluido else "Falha"
    if motivo:
        status += f" - {motivo}"
    exibir_lista_resultados([(arquivo.name, resumo, status)])


# ----------------------------------------

# ---------------- CONFIG ----------------

PASTA_ORIGEM = Path.home() / "Desktop" / "Filmes pai"
PASTA_DESTINO = PASTA_ORIGEM / "Filmes_Corrigidos"
PASTA_BASE = Path(__file__).resolve().parent
ARQUIVO_PARADA = PASTA_BASE / "stop_convertFilme.txt"

PASTA_DESTINO.mkdir(exist_ok=True)

# ----------------------------------------


def simplificar_nome(nome):
    nome = Path(nome).stem

    # Remove grupos entre []
    nome = re.sub(r"\[.*?\]", "", nome)

    # Procura padrão SxxExx
    ep = re.search(r"(S\d{2}E\d{2})", nome, re.IGNORECASE)

    if ep:
        episodio = ep.group(1).upper()

        titulo = nome[:ep.start()]

        titulo = re.sub(r"[._\-]+", " ", titulo)
        titulo = " ".join(titulo.split())

        titulo = titulo.replace(" ", "_")

        return f"{titulo}_{episodio}"

    # Caso seja filme comum
    nome = re.sub(
        r"(WEB.?DL|WEBRip|BluRay|REMUX|HDRip|x264|x265|HEVC|DUAL|AAC|DDP.*|1080p|720p|2160p).*",
        "",
        nome,
        flags=re.IGNORECASE,
    )

    nome = re.sub(r"[._\-]+", " ", nome)
    nome = " ".join(nome.split())

    return nome.replace(" ", "_")


def listar_arquivos_novos(pasta, pasta_destino, processados):
    arquivos = []
    for arquivo in pasta.rglob("*.mkv"):
        if pasta_destino in arquivo.parents:
            continue

        if arquivo.resolve() in processados:
            continue

        arquivos.append(arquivo)

    return arquivos


def converter(entrada, saida):
    comando = [
        "ffmpeg",
        "-y",
        "-i",
        str(entrada),
        "-c:v",
        "copy",
        "-c:a",
        "copy",
        str(saida),
    ]

    try:
        subprocess.run(comando, check=True)
        return True, ""
    except FileNotFoundError:
        motivo = "FFmpeg nao encontrado. Instale o FFmpeg e adicione-o ao PATH."
        print(motivo)
        return False, motivo
    except subprocess.CalledProcessError as erro:
        motivo = f"O FFmpeg terminou com erro: {erro}"
        print(f"Erro ao converter {entrada.name}: {erro}")
        return False, motivo


def processar_arquivos(processados, falhas_alertadas=None):
    if falhas_alertadas is None:
        falhas_alertadas = set()

    arquivos = listar_arquivos_novos(PASTA_ORIGEM, PASTA_DESTINO, processados)
    resultados = []

    for arquivo in arquivos:
        novo_nome = simplificar_nome(arquivo.name)
        destino = PASTA_DESTINO / f"{novo_nome}.mp4"

        if destino.exists():
            print(f"{arquivo.name} -> já existe: {destino.name}")
            processados.add(arquivo.resolve())
            falhas_alertadas.discard((arquivo.resolve(), "falha"))
            resultados.append((arquivo.name, novo_nome, "Ja concluido"))
            continue

        print(f"{arquivo.name}")
        print(f" -> {destino.name}")

        sucesso, motivo = converter(arquivo, destino)
        if sucesso:
            processados.add(arquivo.resolve())
            falhas_alertadas.discard((arquivo.resolve(), "falha"))
            resultados.append((arquivo.name, novo_nome, "Concluido"))
        else:
            print("A conversao falhou. O arquivo sera tentado novamente na proxima verificacao.")
            chave_falha = (arquivo.resolve(), "falha")
            if chave_falha not in falhas_alertadas:
                falhas_alertadas.add(chave_falha)
                resultados.append((arquivo.name, novo_nome, f"Falha - {motivo}"))

    exibir_lista_resultados(resultados)


def monitorar():
    processados = set()
    falhas_alertadas = set()
    print("Monitorando novos arquivos... Pressione Ctrl+C para parar.\n")

    while True:
        if ARQUIVO_PARADA.exists():
            print("Parada solicitada. Encerrando o monitoramento.")
            ARQUIVO_PARADA.unlink(missing_ok=True)
            break

        processar_arquivos(processados, falhas_alertadas)
        time.sleep(5)


if __name__ == "__main__":
    try:
        monitorar()
    except KeyboardInterrupt:
        print("\nMonitoramento encerrado.")