# Smart Video Splitter 🎬✂️ `v0.2.0` (Versão 2)

Aplicativo desktop simples, ultrarrápido e eficiente para dividir vídeos em várias partes sem nenhuma perda de qualidade, utilizando o recurso **Stream Copy** do FFmpeg (`-c copy`).

Desenvolvido em Python com foco em baixo consumo de memória RAM (~25-35 MB) e alto desempenho para notebooks.

---

## 🌟 Novas Funcionalidades na Versão 2 (v0.2.0)

1. **Arrastar e Soltar (Drag & Drop)**: Arraste arquivos de vídeo ou pastas inteiras diretamente para a janela do aplicativo para adicioná-los à fila de processamento.
2. **Fila de Processamento em Lote (Batch Queue)**:
   - Tabela organizada (Treeview) exibindo nome do arquivo, duração, tamanho e status real (*Pendente*, *Processando*, *Concluído*, *Erro*).
   - Botões para adicionar múltiplos vídeos, adicionar pastas inteiras, remover selecionados e limpar a fila.
3. **Barra de Progresso Dupla**:
   - Progresso Geral da Fila (ex: Vídeo 2 de 5 - 40%).
   - Progresso em Tempo Real da Parte/Segmento do Vídeo Atual.
4. **Salvar Configurações Automaticamente (`settings.json`)**:
   - Lembra automaticamente a pasta de saída utilizada, o modo de divisão escolhido (partes vs. duração), e os últimos valores digitados.
5. **Tratamento de Erros Resiliente**:
   - Se um vídeo da fila estiver corrompido ou com erro, o app registra o motivo, marca o status do item e continua o processamento dos vídeos restantes da fila sem interromper a execução.

---

## 📁 Estrutura do Projeto

```text
video_splitter/
├── main.py              # Ponto de entrada da aplicação
├── gui.py               # Interface gráfica v2 (Tkinter/ttk, Drag & Drop windnd, Fila de Vídeos, Barra Dupla)
├── splitter.py          # Motor de divisão de vídeos (individual e lote com resiliência a erros)
├── settings_manager.py  # Gerenciador de persistência de configurações (settings.json)
├── ffmpeg_utils.py      # Utilitários de localização do FFmpeg/FFprobe e metadados de vídeo
├── config.py            # Cores do tema, constantes e configurações v0.2.0
├── build.py             # Script de compilação automatizada com PyInstaller
├── requirements.txt     # Dependências (pyinstaller, windnd, tkinterdnd2)
├── README.md            # Documentação completa
└── tests/               # Suíte de testes unitários
    ├── test_splitter.py
    └── test_settings.py
```

---

## 🚀 Como Executar o Código Fonte

### Pré-requisitos

1. **Python 3.8+** instalado.
2. Dependências:
   ```bash
   pip install -r requirements.txt
   ```

### Execução

```bash
python main.py
```

---

## 🛠️ Como Gerar o Executável (.exe)

Para compilar a Versão 2 no arquivo autônomo `SmartVideoSplitter.exe`:

```bash
python build.py
```

O arquivo gerado estará localizado em:
```text
dist/SmartVideoSplitter.exe
```

---

## 💡 Dicas de Uso

- **Drag & Drop**: Basta arrastar qualquer arquivo de vídeo (ou pasta) do Windows Explorer para dentro da janela do aplicativo.
- **Stream Copy**: Todos os cortes utilizam `-c copy`, garantindo divisão em segundos sem recodificação e zero perda de qualidade.
