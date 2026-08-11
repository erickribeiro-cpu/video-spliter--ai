# Smart Video Analyzer & Splitter 🤖🎬✂️ `v0.3.0` (Versão 3)

Aplicação desktop inteligente de análise de vídeo com IA e divisão de alta velocidade sem nenhuma perda de qualidade via **FFmpeg Stream Copy** (`-c copy`).

Desenvolvido em Python com foco em baixo consumo de memória RAM e alto desempenho para notebooks.

---

## 🌟 Novidades da Versão 3 (v0.3.0) - Análise Inteligente por IA

1. **Transcrição Automática de Áudio (Whisper)**:
   - Extrai a faixa de áudio via FFmpeg em formato otimizado e realiza a transcrição alinhada a marcas de tempo (`[{start, end, text}]`).
2. **Identificação Automática dos Melhores Trechos por IA**:
   - 📱 **Trechos Virais (Shorts / Reels / TikTok)**: Clipes dinâmicos entre 15s e 60s prontos para redes sociais.
   - 🌟 **Highlights**: Os momentos mais marcantes e emocionantes do vídeo.
   - ⚡ **Falas Impactantes & Citações**: Declarações fortes e conclusões principais.
   - 🎓 **Conteúdo Educativo & Tutoriais**: Explicações e conteúdos explicativos.
   - 📝 **Resumo Automático**: Trechos representativos que resumem o vídeo.
   - 🔍 **Palavras-chave Específicas**: Busca por termos específicos digitados pelo usuário.
3. **Tabela Interativa de Trechos Extraídos com Edição de Horários**:
   - Exibe horário inicial, horário final, duração, motivo da seleção e **nível de confiança (%)**.
   - Permite marcar/desmarcar clipes individualmente (`[✓]`).
   - Botão **`✏️ Editar Horários do Trecho`** para ajustar o corte antes da exportação.
4. **Exportação FFmpeg Sem Perda de Qualidade**:
   - Exportação direta dos trechos selecionados via `-c copy` sem re-codificação.
5. **Acompanhamento de Progresso Multi-Etapas**:
   - Progresso individual para **🎙️ Transcrição**, **🧠 Análise por IA** e **✂️ Exportação FFmpeg**.

---

## 📁 Estrutura do Projeto

```text
video_splitter/
├── main.py                  # Entry point da aplicação
├── gui.py                   # Interface Tkinter v3 (Aba Análise IA + Aba Divisão em Lote)
├── ai_analyzer.py           # Motor de inteligência artificial e pontuação de trechos
├── whisper_transcriber.py   # Extração de áudio via FFmpeg e transcrição Whisper
├── splitter.py              # Motor FFmpeg stream copy (divisão e exportação de trechos IA)
├── settings_manager.py      # Persistência de configurações em settings.json
├── ffmpeg_utils.py          # Utilitários de binários e metadados
├── config.py                # Configurações e constantes v0.3.0
├── build.py                 # Script para compilar SmartVideoAnalyzer.exe
├── requirements.txt         # Dependências (pyinstaller, openai-whisper, windnd)
├── README.md                # Documentação v0.3.0
└── tests/                   # Suíte de 11 testes unitários
    ├── test_splitter.py
    ├── test_settings.py
    └── test_ai_analyzer.py
```

---

## 🚀 Como Executar o Código Fonte

### Pré-requisitos

```bash
pip install -r requirements.txt
```

### Execução

```bash
python main.py
```

---

## 🛠️ Como Gerar o Executável (.exe)

Para compilar a Versão 3 no executável `SmartVideoAnalyzer.exe`:

```bash
python build.py
```

O arquivo executável estará localizado em:
```text
dist/SmartVideoAnalyzer.exe
```
