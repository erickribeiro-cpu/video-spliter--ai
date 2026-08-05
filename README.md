# QuickSplit Video 🎬✂️

Aplicativo desktop simples, ultrarrápido e eficiente para dividir arquivos de vídeo em várias partes sem nenhuma perda de qualidade, utilizando o recurso **Stream Copy** do FFmpeg (`-c copy`).

Desenvolvido em Python com foco em baixo consumo de memória RAM (~25-30 MB) e alto desempenho para notebooks.

---

## 🌟 Funcionalidades

- **Sem Perda de Qualidade (Stream Copy)**: O vídeo é cortado diretamente nos quadros-chave sem re-codificação de áudio ou vídeo.
- **Divisão por Número de Partes**: Define em quantas partes iguais você deseja dividir o vídeo.
- **Divisão por Tempo**: Define a duração máxima exata de cada segmento (ex: `00:05:00` para 5 minutos por parte).
- **Interface Gráfica Intuitiva**: Tema escuro moderno, fácil de navegar e responsivo.
- **Barra de Progresso em Tempo Real**: Acompanhe o progresso e o status da divisão.
- **Tratamento Claro de Erros**: Mensagens detalhadas em caso de arquivos inválidos ou ausência do FFmpeg.
- **Executável Portátil (.exe)**: Roda sem necessidade de instalar o Python no computador.

---

## 📁 Estrutura do Projeto

O projeto foi organizado de forma limpa e modular em arquivos separados:

```text
video_splitter/
├── main.py            # Ponto de entrada da aplicação
├── gui.py             # Interface gráfica (Tkinter/ttk com tema Dark)
├── splitter.py        # Motor de divisão de vídeos (integração subprocess com FFmpeg)
├── ffmpeg_utils.py    # Utilitários de busca de binários e leitura de metadados
├── config.py          # Cores do tema, constantes e extensões suportadas
├── build.py           # Script automatizado para gerar o executável (.exe)
├── requirements.txt   # Dependências do projeto
├── README.md          # Documentação do projeto
└── tests/             # Suíte de testes unitários
    └── test_splitter.py
```

---

## 🚀 Como Executar o Código Fonte

### Pré-requisitos

1. **Python 3.8+** instalado.
2. **FFmpeg**: O aplicativo precisa do executável `ffmpeg.exe`. 
   - Se o FFmpeg estiver instalado no `PATH` do sistema, o app o detectará automaticamente.
   - Caso contrário, você pode clicar no botão **"Localizar ffmpeg.exe"** na própria interface do app e indicar a pasta onde o `ffmpeg.exe` está guardado.

### Passos

1. Instale as dependências (opcional, apenas para compilar o executável):
   ```bash
   pip install -r requirements.txt
   ```

2. Execute a aplicação:
   ```bash
   python main.py
   ```

---

## 🛠️ Como Gerar o Executável (.exe)

O projeto inclui um script automatizado (`build.py`) usando o PyInstaller.

Para compilar e gerar o arquivo `QuickSplitVideo.exe`:

```bash
python build.py
```

Após a execução, o arquivo executável estará disponível na pasta `dist/`:
```text
dist/QuickSplitVideo.exe
```

O executável é 100% autônomo (não necessita de instalações adicionais do Python).

---

## 💡 Dicas de Desempenho e Uso

- **Desempenho**: Como a aplicação usa o modo `-c copy`, a velocidade de divisão depende quase exclusivamente da velocidade de leitura/escrita do seu disco (SSD/HD). O consumo de memória RAM do aplicativo é insignificante.
- **FFmpeg**: Para obter o `ffmpeg.exe` para Windows se não tiver instalado, baixe uma versão portable no site oficial [ffmpeg.org](https://ffmpeg.org/download.html) ou [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) e selecione a pasta pelo botão na interface.
