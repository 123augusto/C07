# C07 — Festival de Inovação do Inatel

Projeto de banco de dados para um festival de dois dias com palestras, oficinas e mesas-redondas. A entrega final inclui uma aplicação Python de terminal para cadastrar, listar, filtrar, atualizar e excluir registros nas sete tabelas do MySQL.

## Integrantes

- Augusto Leite Del' Carlo Carneiro, 866, turma L1
- Vitor Augusto do Couto, 536, turma L2

## Entrega final

A pasta [`entrega-final/`](entrega-final/) reúne os arquivos da versão corrigida.

| Arquivo | Função |
| --- | --- |
| [`festival_final.sql`](entrega-final/festival_final.sql) | Cria o banco `festival_inovacao_final`, as sete tabelas, os dados de demonstração e os objetos SQL. |
| [`usuario_aplicacao.sql`](entrega-final/usuario_aplicacao.sql) | Cria o usuário local `festival_app` e concede permissões de leitura e escrita no banco do festival. |
| [`main.py`](entrega-final/main.py) | Ponto de entrada para iniciar o programa. |
| [`festival/`](entrega-final/festival/) | Pacote com a interface de terminal e a navegação dos menus. |
| [`banco.py`](entrega-final/banco.py) | Abre a conexão com o MySQL e executa as operações nas tabelas e as consultas com JOIN. |
| [`requirements.txt`](entrega-final/requirements.txt) | Lista a dependência PyMySQL com suporte à autenticação do MySQL. |

### Estrutura do pacote `festival`

O `main.py` configura a saída do terminal, cria a aplicação e inicia a execução. O pacote `festival` fica ao lado de `main.py` e `banco.py` dentro de `entrega-final/`.

| Módulo | Responsabilidade |
| --- | --- |
| [`festival/aplicacao.py`](entrega-final/festival/aplicacao.py) | `AplicacaoFestival` abre a sessão do MySQL e controla o menu principal e as consultas com JOIN. |
| [`festival/menu_tabela.py`](entrega-final/festival/menu_tabela.py) | `MenuTabela` usa a mesma lógica de cadastro, consulta, atualização e exclusão para as sete tabelas. |
| [`festival/console.py`](entrega-final/festival/console.py) | `Console` lê e valida as entradas e formata os resultados exibidos. |
| [`festival/__init__.py`](entrega-final/festival/__init__.py) | Identifica o diretório `festival` como pacote Python. |

### Como executar

Use MySQL 8.0 e Python 3.10 ou superior. A configuração foi testada com MySQL 8.0.46.

1. Em uma instalação nova, abra o MySQL Workbench com uma conta administradora. Execute `festival_final.sql` e, em seguida, `usuario_aplicacao.sql`. Os scripts de criação são executados uma vez. Guarde o valor da coluna `generated password` retornado pelo comando que cria `festival_app`.
2. No terminal, a partir da raiz do repositório, execute os comandos abaixo. No PyCharm, abra a pasta `entrega-final`, selecione o interpretador usado para instalar as dependências e execute `main.py`.

   ```bash
   cd entrega-final
   python -m pip install -r requirements.txt
   python main.py
   ```

3. Digite a senha do usuário `festival_app` quando for solicitada. O menu aparece após a autenticação. Por padrão, a aplicação usa MySQL em `127.0.0.1:3306` e o banco `festival_inovacao_final`. As variáveis de ambiente `C07_DB_HOST`, `C07_DB_PORT`, `C07_DB_NAME` e `C07_DB_USER` permitem ajustar a conexão. Defina `C07_DB_PASSWORD` no ambiente de execução para usar a senha sem digitá-la a cada sessão.

### Como cadastrar palestrantes e participantes

No menu principal, escolha **2 → 1** para cadastrar um palestrante ou **3 → 1** para cadastrar um participante. Em seguida, escolha uma destas opções.

1. **Cadastrar nova pessoa.** Preencha nome, e-mail e, se quiser, telefone. Para palestrantes, informe o minicurrículo e a área de especialidade, ambos opcionais. Para participantes, informe o tipo de ingresso. O programa escolhe o menor ID livre e usa esse mesmo ID para criar o vínculo.
2. **Vincular pessoa pelo e-mail.** Digite o e-mail de uma pessoa já cadastrada e preencha os dados do papel escolhido. O programa localiza o ID pelo e-mail e avisa se a pessoa já está cadastrada nesse papel.

Quem já tem o banco do festival configurado pode executar o `main.py` atualizado com os dados existentes.

### Reaproveitamento de IDs de pessoas

Ao cadastrar uma pessoa, o programa lê os IDs da tabela `pessoa` em ordem crescente e usa o menor ID positivo disponível. Se existem os IDs `1`, `2` e `4`, a pessoa nova recebe o ID `3`. Se o último registro foi excluído, seu ID também pode ser reaproveitado quando for o menor livre.

A regra vale para cadastros em **Pessoas** e para a opção **Cadastrar nova pessoa** em **Palestrantes** e **Participantes**. Ao vincular uma pessoa já cadastrada pelo e-mail, o programa usa o ID que ela já tem.

### Telefones brasileiros aceitos

O cadastro e a atualização de telefone exigem um DDD de dois dígitos em uso no Brasil.

| Tipo | Formato com DDD | Exemplo só com dígitos |
| --- | --- | --- |
| Fixo | `(35) 3234-5678` (8 dígitos após o DDD, começando por 2, 3, 4, 5 ou 6) | `3532345678` |
| Celular | `(35) 91234-5678` (9 dígitos após o DDD, começando por 9) | `35912345678` |

Você pode usar parênteses no DDD, espaços e hífens como separadores. Também pode informar o prefixo internacional `+55`, como em `+55 (35) 91234-5678`. O programa guarda o número no formato nacional que foi digitado, neste caso `(35) 91234-5678`.

O telefone é opcional. No cadastro, pressione Enter para deixar o campo vazio. Na atualização, digite `:nulo` para remover o valor do campo.

### Como filtrar, conferir e cancelar

- **3. Ver tabela com filtro.** Entre no submenu de uma tabela, escolha um atributo e informe o valor. Para texto, use o valor completo, com as mesmas maiúsculas e os mesmos acentos do cadastro. Em campos opcionais, digite `:nulo` para localizar registros sem valor.
- **4. Atualizar.** Escolha o atributo a editar e digite o novo valor. Selecione **Aplicar filtro** e informe o valor atual que identifica os registros, ou escolha **Todos os registros**. O programa mostra a tabela com os registros selecionados e o novo valor. Confira a prévia e digite `SIM` para confirmar uma atualização com filtro ou `TODOS` para atualizar a tabela inteira.
- **Cancelar uma atualização.** Digite `0` nas telas de escolha ou na confirmação final. Ao digitar o novo valor ou o valor do filtro, use `:cancelar`. O programa volta ao submenu sem gravar a alteração.
- **Conferir cadastro ou exclusão.** Após o cadastro, o programa mostra a linha gravada. Na exclusão, informe a chave primária para ver a linha selecionada antes de confirmar com `SIM`.

### Roteiro de demonstração

- **7 → 2** lista as cinco credenciais da carga inicial.
- **1 → 1** cadastra uma pessoa. O telefone é opcional.
- **8 → 1** relaciona participantes e credenciais, incluindo participantes sem credencial.
- **8 → 2** conta as atividades por espaço, incluindo espaços com zero atividades.
- **8 → 3** mostra as inscrições com o nome do participante, o título da atividade e o status de check-in.

No modelo, `participante` e `palestrante` reaproveitam o ID de `pessoa`. A tabela `inscricoes_atividade` liga participantes e atividades, e `credencial` admite até um registro por participante. Uma atividade pode apontar para outra como pré-requisito.

O script SQL inclui um gatilho para preencher a data da inscrição, uma procedure de check-in, uma função de percentual de presença e uma view com o resumo das atividades.

## Entregas anteriores

- [Modelo do MySQL Workbench](esse_vai_agora_final.mwb)
- [SQL da segunda entrega](segundaEntrega.sql)
- [Script de usuários e permissões das entregas anteriores](usuarios_roles.sql)
