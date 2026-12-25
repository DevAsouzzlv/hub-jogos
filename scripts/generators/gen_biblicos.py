# -*- coding: utf-8 -*-
"""
Generator for "Personagens Bíblicos": personagens organizados por EVENTO bíblico.
Cada subcategoria do filtro é um evento/episódio. Insere o tema em THEME_DATABASE
e os pares de mímica em PARES dentro de js/data.js (idempotente).

Uso (na raiz do repositório):  python3 scripts/generators/gen_biblicos.py
"""
import json
import re
import sys

THEME = "Personagens Bíblicos"

SUBCATEGORIES = {
    "eden_diluvio": ("Éden & Dilúvio", "🌳", "Adão, Eva, Caim, Abel, Noé e a arca"),
    "patriarcas": ("Patriarcas & Matriarcas", "⭐", "Abraão, Sara, Isaque, Rebeca, Jacó, Raquel e Lia"),
    "jose_egito": ("José do Egito", "🧥", "José, os irmãos, Potifar, o copeiro e o faraó dos sonhos"),
    "exodo": ("Êxodo & Deserto", "🔥", "Moisés, Arão, Miriã, Josué, Calebe e a travessia do deserto"),
    "conquista_juizes": ("Conquista & Juízes", "🎺", "Raabe, Débora, Jael, Gideão, Jefté e os juízes de Israel"),
    "sansao_dalila": ("Sansão & Dalila", "💇", "Sansão, Dalila, Manoá e os filisteus"),
    "rute_samuel_saul": ("Rute, Samuel & Saul", "🌾", "Rute, Noemi, Boaz, Ana, Eli, Samuel e o rei Saul"),
    "davi_golias": ("Davi & Golias", "🪨", "Davi, Golias, Mical, Abigail, Bate-Seba, Absalão e Natã"),
    "salomao_reis": ("Salomão & Reis", "👑", "Salomão, Rainha de Sabá, Acabe, Jezabel e os reis divididos"),
    "profetas_at": ("Profetas & Milagres do AT", "🐋", "Elias, Eliseu, Naamã, Jonas, Isaías, Jeremias e Ezequiel"),
    "daniel_ester": ("Daniel, Ester & Exílio", "🦁", "Daniel, fornalha ardente, Nabucodonosor, Ester, Mardoqueu e Neemias"),
    "jo_provacao": ("Jó & a Provação", "🕊️", "Jó, sua esposa e os quatro amigos que discursaram"),
    "natal_jesus": ("Natal & Nascimento de Jesus", "🌟", "Jesus, Maria, José, Isabel, João Batista, os magos e Herodes"),
    "doze_apostolos": ("Os Doze Apóstolos", "🎣", "Pedro, André, João, Tomé, Mateus, Judas Iscariotes e os demais"),
    "milagres_parabolas": ("Milagres & Parábolas", "🌊", "Lázaro, Zaqueu, Bartimeu, o Filho Pródigo, o Bom Samaritano e a parábola da rede"),
    "paixao_ressurreicao": ("Paixão & Ressurreição", "✝️", "Pilatos, Caifás, Barrabás, Dimas, José de Arimateia e a cruz"),
    "emaus_pentecostes": ("Estrada de Emaús & Pentecostes", "🚶", "Cleopas, o companheiro de Emaús, Maria Madalena, Matias e Ananias e Safira"),
    "paulo_igreja": ("Paulo & Igreja Primitiva", "📜", "Paulo, Barnabé, Silas, Timóteo, Estêvão, Lídia, Priscila e Áquila"),
}

# Nome | subcategoria | 4 palavras (1 palavra cada) | frase 1 | frase 2 | 2 associações
RAW = """
Adão | eden_diluvio | origem barro primeiro jardim | O primeiro homem, moldado do pó da terra. | Recebeu a missão de dar nome a todos os animais. | barro, costela
Eva | eden_diluvio | tentação fruto costela mãe | Foi formada de um osso do primeiro homem. | Aceitou a oferta de uma criatura rastejante no jardim. | fruto proibido, costela
Serpente | eden_diluvio | astúcia engano rastejar sussurro | Convenceu o primeiro casal a provar o que era proibido. | Foi condenada a andar rente ao chão. | jardim, fruto
Caim | eden_diluvio | inveja lavrador marca exílio | Primeiro filho que, tomado de ciúmes, tirou a vida do irmão. | Ouviu a pergunta sobre onde estava seu irmão e respondeu com ironia. | oferta, campo
Abel | eden_diluvio | pastor oferta sangue inocente | Seu sacrifício de ovelhas agradou a Deus. | Foi o primeiro a morrer, vítima de ciúmes do irmão. | rebanho, oferta
Enoque | eden_diluvio | caminhada piedade arrebatado sumiço | Andou tão perto de Deus que deixou de ser visto na terra. | Não experimentou a morte, foi levado. | caminhada, céu
Matusalém | eden_diluvio | longevidade idade ancião recorde | Viveu mais anos do que qualquer outro homem registrado. | Sua idade virou sinônimo de pessoa muito velha. | 969 anos, velhice
Noé | eden_diluvio | arca obediência chuva construtor | Construiu um grande barco em terra seca, sob zombaria. | Soltou uma pomba para saber se as águas baixaram. | arca, arco-íris
Sem | eden_diluvio | bênção semita filho herdeiro | Um dos três filhos que entraram no barco, dele descendem os semitas. | Cobriu o pai com respeito, junto do irmão Jafé. | descendência, bênção
Cam | eden_diluvio | desrespeito maldição filho vergonha | Filho que viu o pai em situação constrangedora e contou aos irmãos. | Seu filho Canaã recebeu uma maldição por causa do episódio. | vinhedo, maldição
Jafé | eden_diluvio | expansão filho irmão linhagem | Filho mais novo do construtor do barco, ancestral de povos do norte. | Cobriu o pai de costas, junto com um irmão. | descendência, arca
Ninrode | eden_diluvio | caçador torre poder reino | Poderoso caçador diante do Senhor, fundador de reinos. | Seu nome é ligado ao início das grandes cidades da Mesopotâmia. | caçador, Babel
Abraão | patriarcas | obediência promessa estrelas nômade | Deixou sua terra sem saber para onde ia, só confiando numa promessa. | Quase sacrificou o filho tão esperado, mas um carneiro apareceu. | estrelas, promessa
Sara | patriarcas | riso esperança velhice princesa | Riu ao ouvir que teria um filho aos noventa anos. | Esposa do pai de muitas nações. | riso, tenda
Agar | patriarcas | deserto serva fonte lamento | Serva egípcia expulsa que chorou no deserto com seu menino. | Ouviu uma voz que lhe mostrou um poço. | deserto, poço
Ismael | patriarcas | arqueiro exilado deserto irmão | Filho primogênito do patriarca, nascido da serva. | Foi mandado embora quando o meio-irmão foi desmamado. | arco, deserto
Isaque | patriarcas | riso altar poço filho | Seu nome lembra um riso e carregou a lenha de seu próprio altar. | Foi enganado na bênção por um filho astuto. | lenha, poços
Rebeca | patriarcas | camelos água esposa astúcia | Ofereceu água a um estranho e a todos os seus camelos. | Ajudou o filho favorito a receber a bênção do pai. | camelos, poço
Esaú | patriarcas | caça lentilhas primogenitura peludo | Vendeu seu direito de filho mais velho por um prato de comida. | Ficou furioso ao ver a bênção ir para o irmão gêmeo. | guisado, caça
Jacó | patriarcas | escada luta astúcia gêmeo | Sonhou com uma escada cheia de anjos subindo e descendo. | Lutou até o amanhecer e ganhou um novo nome. | escada, doze filhos
Lia | patriarcas | véu fecundidade irmã olhos | Foi dada em casamento no lugar da irmã mais bela. | Mãe de seis dos futuros doze tribos. | véu, filhos
Raquel | patriarcas | pastora amor beleza ídolos | Jacó trabalhou sete anos para casar com ela. | Morreu ao dar à luz o caçula. | pastora, poço
Ló | patriarcas | sobrinho cidade sal fuga | Escapou de uma cidade condenada com as duas filhas. | Sua esposa virou uma estátua ao olhar para trás. | Sodoma, sal
Melquisedeque | patriarcas | sacerdote pão rei misterioso | Rei e sacerdote que abençoou o patriarca com pão e vinho. | Aparece rapidamente e é lembrado como figura sem genealogia. | Salém, dízimo
José do Egito | jose_egito | túnica sonhos cisterna intérprete | Teve sonhos em que os irmãos se curvavam diante dele. | Foi vendido e tornou-se governador numa terra estrangeira. | túnica colorida, sonhos
Benjamim | jose_egito | caçula taça reencontro amado | Caçula cuja taça foi achada no saco de cereais. | Último filho de Raquel. | taça, caçula
Judá | jose_egito | oferta resgate líder irmão | Ofereceu-se como escravo no lugar do irmão mais novo. | Sugeriu vender o irmão em vez de matá-lo. | tribo, leão
Rúben | jose_egito | primogênito cisterna culpa hesitação | Tentou salvar o irmão da cisterna, mas chegou tarde. | Perdeu a primazia por um erro grave. | primogênito, cisterna
Potifar | jose_egito | oficial capitão confiança egípcio | Oficial do faraó que confiou a casa a um escravo hebreu. | Mandou prender o servidor depois de uma acusação. | guarda, casa
Esposa de Potifar | jose_egito | acusação manto sedução falsa | Agarrou o manto de um jovem e o acusou falsamente. | Seu testemunho mandou um inocente para a prisão. | manto, prisão
Copeiro do Faraó | jose_egito | sonho videira lembrança esquecido | Sonhou com uma videira e foi esquecido dois anos na prisão. | Lembrou do intérprete de sonhos quando o rei teve pesadelos. | taça, videira
Padeiro do Faraó | jose_egito | cestos pássaros sonho forca | Seu sonho com cestos de pão comidos por aves foi mau sinal. | Teve um destino trágico na interpretação do prisioneiro. | pães, cestas
Faraó de José | jose_egito | sonho vacas espigas governante | Sonhou com vacas magras devorando vacas gordas. | Fez de um prisioneiro hebreu seu governador. | vacas, espigas
Efraim | jose_egito | bênção neto cruzadas tribo | Recebeu a bênção da mão direita mesmo sendo o caçula. | Filho de José com uma egípcia. | neto, bênção
Manassés | jose_egito | primogênito neto tribo esquecimento | Seu nome lembra o esquecimento das dores. | Foi o neto mais velho abençoado com a mão esquerda. | neto, tribo
Moisés | exodo | sarça cajado tábuas libertador | Salvo num cesto no rio, libertou um povo escravizado. | Viu um arbusto que ardia sem se consumir. | sarça, mar
Arão | exodo | intermediário sacerdote bezerro cajado | Falou ao faraó em nome do irmão gago. | Fez um bezerro de ouro enquanto o líder estava no monte. | cajado florido, sacerdote
Miriã | exodo | pandeiro irmã profetisa lepra | Vigiou o cesto no rio e depois dançou com pandeiro. | Ficou doente por falar mal do irmão. | pandeiro, cesto
Zípora | exodo | esposa circuncisão midianita pedra | Esposa midianita que agiu com rapidez para salvar o marido. | Filha de um sacerdote de Midiã. | pastor, pedra
Faraó do Êxodo | exodo | pragas teimosia coração rio | Endureceu o coração diante de dez desastres. | Perdeu os carros de guerra no mar. | pragas, carros
Jetro | exodo | sogro conselho sacerdote Midiã | Sugeriu ao genro dividir o trabalho de julgar. | Sacerdote de Midiã, pai de uma esposa. | conselho, juízes
Josué | exodo | sucessor trombetas muralha espião | Sucedeu ao grande líder e entrou na terra prometida. | Mandou o sol parar no céu. | Jericó, sol
Calebe | exodo | espião confiança montanha vigor | Dos doze espiões, um dos dois que acreditaram na conquista. | Aos oitenta e cinco anos ainda pediu uma montanha. | espiões, Hebrom
Corá | exodo | rebelião terra incensário revolta | Liderou uma revolta e a terra se abriu sob seus pés. | Quis tomar o lugar do sacerdócio. | incenso, abismo
Balaão | exodo | jumenta profeta maldição bênção | Sua jumenta enxergou o anjo antes dele. | Contratado para amaldiçoar, só conseguiu abençoar. | jumenta, anjo
Raabe | conquista_juizes | cordão escarlate espiã hospedeira | Escondeu espiões em sua casa sobre a muralha. | Sua casa foi poupada ao ser marcada por um fio vermelho. | cordão, Jericó
Acã | conquista_juizes | espólio ouro roubo vale | Escondeu objetos proibidos e trouxe derrota ao povo. | Foi apedrejado num vale. | manto babilônico, tenda
Débora | conquista_juizes | palmeira juíza canção estratégia | Julgava o povo debaixo de uma palmeira. | Foi à guerra ao lado do general hesitante. | palmeira, cântico
Baraque | conquista_juizes | general hesitação exército carros | Só foi à batalha se a juíza fosse junto. | Venceu os carros de ferro, mas a honra foi para uma mulher. | monte Tabor, general
Jael | conquista_juizes | estaca tenda leite vitória | Ofereceu leite a um general cansado e o derrotou com uma estaca. | Era mulher de uma tenda de nômades. | tenda, martelo
Sísera | conquista_juizes | general carros fuga tenda | Fugiu a pé e se escondeu numa tenda. | Comandou novecentos carros de ferro. | carros, leite
Gideão | conquista_juizes | trombetas lâmpadas trezentos tosão | Pediu sinais com um tosão de lã molhado e seco. | Venceu com trezentos homens, jarros e tochas. | tosão, jarros
Jefté | conquista_juizes | voto filha guerreiro promessa | Fez uma promessa precipitada antes da batalha. | Era filho de uma prostituta e foi expulso pelos irmãos. | voto, Gileade
Eúde | conquista_juizes | canhoto punhal rei gordo | Juiz canhoto que escondeu uma espada curta sob a roupa. | Libertou o povo de um rei moabita. | canhoto, punhal
Abimeleque | conquista_juizes | usurpador pedra torre filho | Matou setenta irmãos para tomar o poder. | Morreu quando uma mulher jogou uma pedra de moinho. | moinho, torre
Sansão | sansao_dalila | cabelo força leão nazireu | Sua força estava nos cabelos longos que nunca foram cortados. | Derrubou o templo com as próprias mãos. | cabelo, colunas
Dalila | sansao_dalila | traição navalha segredo filisteia | Insistiu até descobrir o segredo da força de seu amante. | Foi paga com moedas de prata pelos governantes. | tesoura, prata
Manoá | sansao_dalila | pai anjo oferta promessa | Perguntou ao mensageiro celestial como criar o filho prometido. | Viu um anjo subir nas chamas do sacrifício. | anjo, altar
Mulher de Timna | sansao_dalila | enigma casamento choro filisteia | Chorou por sete dias até arrancar a resposta de um enigma. | Seu casamento terminou em tragédia e vingança. | enigma, banquete
Príncipes Filisteus | sansao_dalila | governantes prata cegueira festa | Governantes que ofereceram prata pela traição. | Fizeram festa no templo enquanto o prisioneiro cego virava moinho. | prata, templo
Dagom | sansao_dalila | ídolo peixe templo deus | Deus filisteu cuja estátua caiu diante de uma arca. | Seu templo foi o palco da queda final de um juiz. | templo, ídolo
Rute | rute_samuel_saul | lealdade espigas estrangeira colheita | Disse que o povo da sogra seria o seu povo. | Colhia espigas nos campos para sustentar a família. | espigas, Moabe
Noemi | rute_samuel_saul | sogra amargura retorno viúva | Pediu que a chamassem de Mara, por causa da amargura. | Voltou a Belém sem marido e sem filhos. | viúva, Belém
Boaz | rute_samuel_saul | resgatador campo bondade parente | Deixou propositalmente espigas para uma moabita colher. | Foi o parente que resgatou a família. | campo, sandália
Ana | rute_samuel_saul | oração templo lágrimas promessa | Orava tão intensamente que o sacerdote pensou que estivesse embriagada. | Prometeu dedicar o filho tão esperado. | lágrimas, templo
Eli | rute_samuel_saul | sacerdote cegueira filhos cadeira | Sacerdote idoso que caiu da cadeira ao saber da perda da arca. | Criou um menino que ouviu a voz à noite. | cadeira, Siló
Samuel | rute_samuel_saul | voz noite ungidor profeta | Ouviu a voz ainda menino e respondeu: fala, que teu servo ouve. | Ungiu dois reis com óleo. | óleo, chamado
Saul | rute_samuel_saul | coroa lança ciúmes rei | Primeiro rei, alto, que acabou perseguindo seu sucessor. | Consultou uma mulher que falava com mortos. | lança, Gilboa
Jônatas | rute_samuel_saul | amizade arco aliança príncipe | Príncipe que protegeu o melhor amigo do próprio pai. | Deu sua túnica e seu arco como sinal de aliança. | arco, amizade
Bruxa de Endor | rute_samuel_saul | necromante sombra consulta noite | Invocou um profeta falecido a pedido de um rei desesperado. | Vivia numa vila onde adivinhação era proibida. | sombra, caverna
Davi | davi_golias | funda harpa pastor salmos | Pastor que derrubou um gigante com uma pedra. | Compôs cânticos e tocava para acalmar o rei. | funda, harpa
Golias | davi_golias | gigante armadura desafio filisteu | Desafiou o exército por quarenta dias. | Tinha quase três metros e vestia armadura de bronze. | gigante, pedra
Jessé | davi_golias | pai oitavo Belém ovelhas | Pai de oito filhos, e o caçula cuidava das ovelhas. | Seu nome fica ligado a uma raiz profética. | Belém, filhos
Mical | davi_golias | janela filha esposa riso | Ajudou o marido a fugir descendo por uma janela. | Zombou dele ao vê-lo dançar diante da arca. | janela, dança
Abigail | davi_golias | sábia pão paz esposa | Levou pães e vinho para evitar um massacre. | Foi inteligente onde o marido foi tolo. | jumentos, paz
Bate-Seba | davi_golias | banho esposa mãe terraço | Foi vista tomando banho do terraço de um palácio. | Mãe do rei que construiu o templo. | terraço, banho
Urias | davi_golias | soldado lealdade guerra heteu | Recusou-se a ir para casa enquanto seus companheiros estavam em campo. | Foi enviado à linha de frente com uma carta fatal. | carta, soldado
Natã | davi_golias | parábola profeta ovelha repreensão | Contou a história da ovelhinha de um pobre para confrontar o rei. | Disse ao monarca: tu és o homem. | ovelhinha, repreensão
Absalão | davi_golias | cabelo rebelião carvalho filho | Seu cabelo ficou preso nos galhos de uma árvore. | Conspirou contra o próprio pai. | cabelo, carvalho
Joabe | davi_golias | general lança comandante frio | Comandante do exército que não hesitava em agir. | Matou o filho rebelde mesmo contra ordens. | comandante, lança
Mefibosete | davi_golias | coxo mesa herdeiro bondade | Neto do primeiro rei, manco desde a infância. | Foi convidado a comer sempre à mesa real. | mesa, manco
Salomão | salomao_reis | sabedoria templo bebê rei | Mandou dividir uma criança ao meio para descobrir a mãe verdadeira. | Pediu sabedoria em vez de riquezas. | templo, sabedoria
Rainha de Sabá | salomao_reis | visita enigmas presentes especiarias | Viajou de longe para testar o rei com perguntas difíceis. | Disse que nem a metade lhe havia sido contada. | especiarias, camelos
Roboão | salomao_reis | arrogância impostos conselheiros divisão | Ouviu os jovens e aumentou o peso dos impostos. | Seu reino dividiu-se em dois. | jovens, divisão
Jeroboão | salomao_reis | bezerros divisão norte rebelde | Liderou dez tribos e colocou bezerros de ouro em santuários. | Primeiro rei do reino do norte. | bezerros, norte
Hirão | salomao_reis | cedro amigo madeira aliado | Rei de Tiro que enviou cedros para a construção. | Foi aliado de Davi e de seu filho. | cedro, Tiro
Acabe | salomao_reis | vinha esposa idolatria rei | Desejou a vinha de um vizinho e consentiu com um crime. | Rei do norte casado com uma princesa fenícia. | vinha, Samaria
Jezabel | salomao_reis | baal sacerdotes janela cães | Perseguiu profetas e promoveu um deus de tempestade. | Foi jogada de uma janela. | cães, janela
Nabote | salomao_reis | vinha herança recusa pedras | Recusou vender a herança dos pais. | Foi condenado por falsas testemunhas. | vinha, pedras
Ben-Hadade | salomao_reis | rei cerco guerra Arã | Rei de Damasco que cercou a capital do norte. | Foi poupado pelo rei de Israel numa batalha. | Damasco, cerco
Elias | profetas_at | corvos fogo carro Carmelo | Foi alimentado por aves no deserto. | Subiu ao céu num redemoinho com carro de fogo. | corvos, carruagem
Eliseu | profetas_at | manto machado óleo sucessor | Recebeu o manto de seu mestre. | Fez um machado de ferro flutuar. | manto, óleo
Naamã | profetas_at | lepra rio banho general | General que quase recusou curar-se num rio pequeno. | Mergulhou sete vezes e sua pele ficou como a de criança. | Jordão, sete
Geazi | profetas_at | ganância lepra servo moedas | Mentiu para ficar com presentes que o mestre recusara. | Herdou a doença que o outro curou. | presentes, pele
Jonas | profetas_at | peixe fuga Nínive aboboreira | Fugiu de uma missão e passou três dias numa criatura marinha. | Ficou irritado quando uma cidade se arrependeu. | baleia, Társis
Isaías | profetas_at | carvão visão Emanuel lábios | Teve os lábios purificados por uma brasa. | Anunciou um menino chamado Deus conosco. | brasa, visão
Jeremias | profetas_at | lágrimas cinto oleiro jovem | Chamado de profeta chorão, ainda era jovem ao ser chamado. | Foi lançado numa cisterna de lama. | cisterna, lágrimas
Ezequiel | profetas_at | ossos vale visão rodas | Viu um vale de ossos secos voltar à vida. | Teve visões de rodas dentro de rodas. | ossos, rodas
Oseias | profetas_at | casamento infiel amor fidelidade | Casou-se com uma mulher infiel para ilustrar o amor persistente. | Seus filhos receberam nomes simbólicos. | Gômer, fidelidade
Daniel | daniel_ester | leões sonho oração Babilônia | Passou a noite com feras famintas sem ser ferido. | Interpretou uma escrita misteriosa na parede. | covil, leões
Sadraque | daniel_ester | fornalha chamas amigos recusa | Recusou reverenciar uma estátua e foi lançado no fogo. | Saiu ileso, sem cheiro de fumaça. | fornalha, estátua
Mesaque | daniel_ester | fornalha companheiro fogo lealdade | Um dos três jovens que enfrentaram o rei da Babilônia. | Foi renomeado na corte estrangeira. | fornalha, estátua
Abede-Nego | daniel_ester | fornalha quarto estátua lealdade | Viu uma quarta figura caminhando entre as chamas. | Mesmo ameaçado, disse que seu Deus os poderia livrar. | fornalha, estátua
Nabucodonosor | daniel_ester | rei estátua loucura sonho | Comeu capim como boi por um tempo. | Sonhou com uma estátua de vários metais. | estátua, Babilônia
Belsazar | daniel_ester | banquete mão parede festa | Viu dedos escrevendo numa parede durante uma festa. | Usou taças do templo em sua orgia. | escrita, taças
Dario | daniel_ester | decreto cova rei lamento | Assinou uma lei que prejudicou seu melhor conselheiro. | Passou a noite sem dormir preocupado. | decreto, selo
Ester | daniel_ester | rainha coragem jejum concurso | Arriscou a vida ao aparecer diante do rei sem ser chamada. | Revelou ser do povo que seria destruído. | rainha, jejum
Mardoqueu | daniel_ester | primo porta cavalo lealdade | Descobriu uma conspiração e foi honrado num cavalo real. | Criou a prima órfã como filha. | cavalo, porta
Hamã | daniel_ester | forca ódio conselheiro edito | Construiu uma forca para o inimigo e acabou nela. | Conseguiu uma lei para exterminar um povo. | forca, sorte
Assuero | daniel_ester | rei rainha festa Pérsia | Rei persa que escolheu uma nova rainha entre muitas jovens. | Perdeu o sono e mandou ler os registros. | Pérsia, cetro
Neemias | daniel_ester | muralha copeiro reconstrução trombeta | Copeiro do rei que voltou para reconstruir muros. | Trabalhou com uma mão na obra e outra na arma. | muralha, Jerusalém
Esdras | daniel_ester | escriba lei leitura retorno | Leu o livro da lei diante de todo o povo. | Liderou um retorno de exilados. | rolo, escriba
Jó | jo_provacao | paciência perdas cinzas sofrimento | Perdeu filhos, bens e saúde, mas manteve a fé. | Foi desafiado por uma conversa nos céus. | paciência, cinzas
Esposa de Jó | jo_provacao | desespero amarga conselho cinzas | Sugeriu ao marido amaldiçoar a Deus e morrer. | Perdeu todos os filhos num dia. | amargura, conselho
Elifaz | jo_provacao | amigo discurso sombra acusação | Amigo que acusou o sofredor de ter pecado. | Descreveu uma visão noturna que gelou seu corpo. | visão, discurso
Bildade | jo_provacao | amigo tradição retribuição discurso | Defendeu que o sofrimento sempre vem de culpa. | Falou depois do primeiro amigo. | tradição, justiça
Zofar | jo_provacao | amigo dureza justiça discurso | O terceiro amigo que fez o discurso mais duro. | Acusou o amigo de ser punido menos do que merecia. | justiça, dureza
Eliú | jo_provacao | jovem ira respeito sabedoria | Jovem que falou depois dos mais velhos com raiva. | Defendeu a grandeza de Deus antes da resposta final. | juventude, ira
Jesus | natal_jesus | manjedoura cruz salvador carpinteiro | Nasceu numa manjedoura e se tornou o centro da fé cristã. | Andou sobre as águas e multiplicou pães. | manjedoura, cruz
Maria | natal_jesus | anunciação mãe magnificat virgem | Disse: faça-se em mim segundo a tua palavra. | Guardou todas as coisas em seu coração. | anjo, mãe
José de Nazaré | natal_jesus | carpinteiro sonho fuga justo | Recebeu avisos em sonhos e levou a família ao Egito. | Trabalhava com madeira. | carpintaria, sonhos
Isabel | natal_jesus | prima idade gravidez visita | Sentiu a criança pular no ventre quando a prima chegou. | Concebeu na velhice, depois de longos anos estéril. | prima, ventre
Zacarias | natal_jesus | mudez sacerdote incenso anjo | Ficou mudo por não acreditar numa notícia angelical. | Voltou a falar ao escrever o nome do filho. | tabuinha, incenso
João Batista | natal_jesus | deserto gafanhotos Jordão precursor | Vestia pelos de camelo e comia mel silvestre. | Foi decapitado a pedido de uma jovem. | gafanhotos, Jordão
Gabriel | natal_jesus | anjo mensageiro anunciação trombeta | Mensageiro celeste que visitou uma jovem em Nazaré. | Também apareceu ao profeta Daniel. | anunciação, anjo
Herodes | natal_jesus | massacre rei medo crianças | Ordenou matar meninos pequenos por temer um rival. | Reinava na Judeia quando o Messias nasceu. | Belém, estrela
Gaspar | natal_jesus | magos estrela presente oriente | Um dos viajantes que seguiu um astro até Belém. | Trouxe presentes ao recém-nascido. | estrela, ouro
Melquior | natal_jesus | magos estrela incenso oriente | Um dos sábios do Oriente que se prostrou diante da criança. | Viajou seguindo um brilho no céu. | estrela, incenso
Baltazar | natal_jesus | magos estrela mirra oriente | Terceiro viajante da tradição, ofereceu um presente funerário. | Voltou por outro caminho para não encontrar o tirano. | estrela, mirra
Simeão | natal_jesus | templo ancião consolação luz | Segurou o bebê no templo e disse que já podia partir em paz. | Esperava a consolação de seu povo. | templo, bênção
Ana Profetisa | natal_jesus | viúva templo jejum oração | Viúva de oitenta e quatro anos que servia no templo. | Louvou a Deus ao ver a criança. | viúva, templo
Pedro | doze_apostolos | rocha negação redes chaves | Negou três vezes antes do canto do galo. | Caminhou sobre as águas, mas afundou. | chaves, galo
André | doze_apostolos | irmão peixes apresentador pescador | Apresentou o irmão ao mestre e levou um menino com pães. | Foi um dos primeiros chamados. | peixes, irmão
Tiago (irmão de João) | doze_apostolos | trovão pescador filho Zebedeu | Filho do trovão que foi um dos três mais próximos. | Foi o primeiro apóstolo martirizado. | trovão, Zebedeu
João | doze_apostolos | amado águia Patmos evangelho | O discípulo que o mestre amava, recostou-se no peito dele. | Escreveu o último livro da Bíblia no exílio. | Patmos, águia
Filipe | doze_apostolos | pergunta pães aproximação Natanael | Perguntou onde comprar pão para a multidão. | Trouxe um amigo debaixo da figueira. | pães, figueira
Bartolomeu | doze_apostolos | figueira amigo Natanael sinceridade | Foi visto debaixo de uma figueira antes de ser chamado. | Elogiado como alguém sem falsidade. | figueira, sinceridade
Mateus | doze_apostolos | cobrador moedas mesa Levi | Deixou a mesa de impostos para seguir o mestre. | Escreveu um dos evangelhos. | impostos, banquete
Tomé | doze_apostolos | dúvida mãos cicatrizes gêmeo | Só acreditou ao ver as marcas. | Disse: Senhor meu e Deus meu. | dedos, cicatrizes
Tiago de Alfeu | doze_apostolos | menor discreto pequeno silêncio | Apóstolo cujo apelido o distinguia do outro de mesmo nome. | Quase nada se sabe de seus feitos. | menor, silêncio
Tadeu | doze_apostolos | parente carta zelo nome | Apóstolo com nome parecido ao traidor. | Perguntou na última ceia por que o mestre se mostraria só a eles. | carta, nome
Simão Zelote | doze_apostolos | zelote revolucionário fervor patriota | Pertenceu a um grupo que lutava contra Roma. | Seguiu o mestre junto a um cobrador de impostos. | zelo, rebelde
Judas Iscariotes | doze_apostolos | traição moedas beijo bolsa | Entregou o mestre com um beijo por trinta moedas de prata. | Cuidava da bolsa do grupo. | moedas, beijo
Lázaro | milagres_parabolas | sepulcro ressuscitado amigo Betânia | Estava há quatro dias no túmulo quando ouviu: sai para fora. | Irmão de duas irmãs de Betânia. | túmulo, faixas
Marta de Betânia | milagres_parabolas | serviço cozinha irmã ocupada | Reclamou que a irmã não ajudava na casa. | Confessou fé diante da morte do irmão. | cozinha, serviço
Maria de Betânia | milagres_parabolas | perfume pés escuta irmã | Ungiu os pés do mestre com perfume caro. | Escolheu a boa parte, sentada ouvindo. | perfume, pés
Zaqueu | milagres_parabolas | sicômoro baixo cobrador devolução | Subiu numa árvore para ver o mestre passar. | Prometeu devolver quatro vezes o que tinha roubado. | árvore, hóspede
Bartimeu | milagres_parabolas | cego manto grito visão | Gritou mais alto quando mandaram calar-se. | Jogou o manto fora e correu para ser curado. | manto, estrada
Nicodemos | milagres_parabolas | noite fariseu nascer perfume | Visitou o mestre de noite para fazer perguntas. | Ajudou a preparar o corpo após a crucificação. | noite, mirra
Mulher Samaritana | milagres_parabolas | poço água sede marido | Encontrou um viajante cansado ao meio-dia em um poço. | Deixou o cântaro para anunciar o que viu. | cântaro, poço
Jairo | milagres_parabolas | filha sinagoga menina esperança | Chefe da sinagoga que implorou pela filha doente. | Ouviu: não temas, crê somente. | menina, sinagoga
Mulher do Fluxo de Sangue | milagres_parabolas | toque manto doze cura | Tocou a borda de um manto e foi curada. | Sofreu por doze anos com médicos que não ajudaram. | manto, multidão
Filho Pródigo | milagres_parabolas | herança porcos retorno festa | Gastou a herança e acabou cuidando de porcos. | Foi recebido de braços abertos com um bezerro cevado. | anel, banquete
Bom Samaritano | milagres_parabolas | estrada óleo estalagem compaixão | Parou para ajudar quem foi assaltado enquanto outros passaram. | Pagou a estadia do ferido. | estrada, óleo
Semeador | milagres_parabolas | sementes terreno espinhos colheita | Lançou sementes em solos diferentes. | Uma parte caiu entre pedras e outra entre espinhos. | sementes, solo
Pescadores da Rede | milagres_parabolas | peixes rede separação margem | Lançaram a rede e separaram o que prestava do que não. | Parábola do fim dos tempos feita com peixes bons e ruins. | rede, praia
Publicano e Fariseu | milagres_parabolas | templo oração humildade golpe | Um orava com orgulho; o outro batia no peito. | Só um voltou justificado para casa. | templo, orgulho
Pilatos | paixao_ressurreicao | lavou mãos governador inocente | Lavou as mãos diante da multidão. | Perguntou: o que é a verdade? | bacia, Roma
Caifás | paixao_ressurreicao | sacerdócio conselho acusação túnica | Rasgou as vestes ao ouvir a declaração do réu. | Presidiu o julgamento noturno. | sumo-sacerdote, conselho
Barrabás | paixao_ressurreicao | preso libertado multidão troca | Foi solto no lugar do inocente a pedido do povo. | Era um prisioneiro famoso por revolta e homicídio. | preso, multidão
Simão Cireneu | paixao_ressurreicao | cruz ajuda passante carregador | Foi obrigado a carregar a cruz de outro. | Vinha do campo quando foi parado por soldados. | cruz, Cirene
José de Arimateia | paixao_ressurreicao | túmulo linho rico discípulo | Rico e discreto, emprestou seu túmulo novo. | Pediu o corpo a um governador. | sepulcro, linho
Dimas | paixao_ressurreicao | ladrão paraíso arrependimento hoje | Ouviu: hoje estarás comigo no paraíso. | Reconheceu a inocência do condenado ao lado. | cruz, paraíso
Gestas | paixao_ressurreicao | ladrão zombaria cruz ironia | Zombou do condenado ao seu lado em vez de pedir ajuda. | Foi crucificado ao lado direito ou esquerdo do inocente. | cruz, zombaria
Centurião Romano | paixao_ressurreicao | soldado lança confissão guarda | Viu os fenômenos e declarou: de fato, este era filho de Deus. | Comandava a execução no monte. | soldado, lança
Malco | paixao_ressurreicao | orelha espada servo noite | Teve a orelha cortada no jardim e curada logo depois. | Servo do sumo sacerdote. | orelha, espada
Herodes Antipas | paixao_ressurreicao | zombaria manto palácio tetrarca | Mandou vestir o réu com um manto branco e zombou dele. | Mandou prender e matar o precursor. | manto, palácio
Cleopas | emaus_pentecostes | estrada Emaús caminhante ceia | Andou numa estrada sem reconhecer o companheiro de viagem. | Disse: não ardia o nosso coração? | estrada, pão
Companheiro de Emaús | emaus_pentecostes | estrada anônimo pão ardência | Caminhava ao lado do amigo sem reconhecer quem os acompanhava. | Reconheceu o viajante só ao partir do pão. | estrada, pão
Maria Madalena | emaus_pentecostes | jardim túmulo vaso aparição | Foi a primeira a ver o túmulo vazio e a encontrar o ressuscitado. | Confundiu-o com o jardineiro. | jardim, perfume
Matias | emaus_pentecostes | sorteio substituto doze escolhido | Foi escolhido por sorteio para ocupar uma vaga. | Substituiu o traidor. | sorteio, vaga
Ananias | emaus_pentecostes | mentira venda terra queda | Reteve parte do valor da venda e mentiu aos líderes. | Caiu sem vida diante dos apóstolos. | terra, dinheiro
Safira | emaus_pentecostes | mentira venda terra esposa | Repetiu a mentira do marido poucas horas depois. | Foi surpreendida quando entraram os jovens. | terra, dinheiro
Tabita | emaus_pentecostes | costureira vestes viúvas ressurreição | Fazia roupas para viúvas e foi chamada de volta à vida. | Também conhecida como Dorcas. | agulha, vestes
Paulo | paulo_igreja | Damasco estrada cartas cegueira | Perseguidor que foi cegado por uma luz a caminho de uma cidade. | Escreveu muitas cartas das prisões. | cartas, Damasco
Barnabé | paulo_igreja | encorajador apresentação parceria venda | Apelidado filho da consolação, vendeu um campo para ajudar. | Apresentou o antigo perseguidor aos demais. | campo, consolação
Silas | paulo_igreja | prisão canto terremoto companheiro | Cantou na prisão à meia-noite até um terremoto abrir as portas. | Viajou como parceiro missionário. | correntes, hino
Timóteo | paulo_igreja | jovem carta discípulo mãe | Jovem discípulo que recebeu duas cartas de um mestre. | Foi criado pela mãe e avó na fé. | carta, jovem
Lucas | paulo_igreja | médico historiador evangelho Atos | Médico que escreveu um evangelho e a sequência. | Viajou como companheiro de um missionário. | médico, Atos
Marcos | paulo_igreja | jovem evangelho fuga primo | Segundo a tradição, escreveu o evangelho mais curto. | Abandonou uma viagem missionária e depois foi reabilitado. | evangelho, primo
Estêvão | paulo_igreja | apedrejado diácono visão mártir | Primeiro mártir, viu os céus abertos antes de morrer. | Orou por quem o apedrejava. | pedras, diácono
Filipe Diácono | paulo_igreja | carruagem etíope batismo estrada | Explicou o profeta a um viajante e o batizou no caminho. | Foi levado pelo espírito de um lugar a outro. | estrada, batismo
Eunuco Etíope | paulo_igreja | carruagem rolo água viajante | Lia Isaías sem entender, quando alguém se aproximou. | Perguntou: o que impede que eu seja batizado? | rolo, água
Cornélio | paulo_igreja | centurião visão generoso gentio | Oficial romano que recebeu uma visão e chamou um pescador. | Foi o primeiro não judeu a ser acolhido na igreja. | centurião, visão
Lídia | paulo_igreja | tintureira púrpura casa vendedora | Vendedora de tecidos caros que abriu sua casa. | Foi a primeira convertida na Europa. | púrpura, rio
Priscila | paulo_igreja | tendas casal mestra hospitalidade | Fabricava tendas com o marido e ensinou um orador. | Hospedou uma igreja em sua casa. | tendas, casal
Áquila | paulo_igreja | tendas casal artesão exílio | Artesão que viajou de Roma a Corinto com a esposa. | Trabalhou ao lado de um missionário no mesmo ofício. | tendas, casal
Êutico | paulo_igreja | janela sono sermão queda | Dormiu durante um sermão longo e caiu da janela. | Foi trazido de volta à vida depois de um abraço. | janela, sono
Herodes Agripa | paulo_igreja | perseguidor prisão vermes discurso | Prendeu um apóstolo, que foi libertado por um anjo. | Aceitou ser chamado de deus e sofreu consequências. | prisão, discurso
"""

# Pares de mímica "A|B" (as duas pontas precisam existir no banco)
PARES_BIBLICOS = [
    "Moisés|Josué", "Davi|Golias", "Sansão|Dalila", "Caim|Abel", "Adão|Eva",
    "Abraão|Sara", "Jacó|Esaú", "Isaque|Ismael", "Raquel|Lia", "José do Egito|Benjamim",
    "Pedro|Paulo", "Pedro|João", "Judas Iscariotes|Pilatos", "Maria|Isabel", "Elias|Eliseu",
    "Davi|Salomão", "Davi|Saul", "Noé|Moisés", "Rute|Noemi", "Rute|Ester",
    "Débora|Jael", "Gideão|Sansão", "Jezabel|Dalila", "Acabe|Jezabel",
    "Marta de Betânia|Maria de Betânia", "Zacarias|Isabel", "João Batista|Elias",
    "Nabucodonosor|Belsazar", "Pilatos|Herodes Antipas", "Pilatos|Caifás",
    "Estêvão|Paulo", "Barnabé|Silas", "Cleopas|Companheiro de Emaús", "Tomé|Pedro",
    "Mateus|Zaqueu", "Filho Pródigo|Bom Samaritano", "Daniel|Sadraque",
    "Mesaque|Abede-Nego", "Ananias|Safira", "Gaspar|Melquior", "Jonas|Elias",
    "Faraó de José|Faraó do Êxodo", "Dimas|Gestas", "Priscila|Áquila", "Sem|Cam",
]


def build_items():
    items = []
    for line in RAW.strip().splitlines():
        name, sub, words, p1, p2, assoc = [x.strip() for x in line.split(" | ")]
        w = words.split()
        a, b = [x.strip() for x in assoc.split(",", 1)]
        phrases = [p1, p2, f"Geralmente associado e lembrado por {a} ou {b}."]
        items.append({
            "name": name,
            "sub": sub,
            "word": w[0],
            "phrase": p1,
            "words": w,
            "phrases": phrases,
        })
    return items


def build_theme():
    subs = {}
    for key, (label, icon, desc) in SUBCATEGORIES.items():
        subs[key] = {"label": label, "icon": icon, "desc": desc}
    return {"icon": "📖", "color": "#c8a24a", "subcategories": subs, "items": build_items()}


def indent_block(text, spaces):
    pad = " " * spaces
    return "\n".join((pad + ln) if ln else ln for ln in text.splitlines())


def main(path="js/data.js"):
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    if f'"{THEME}": {{' in src:
        print("Tema já presente em data.js; nada a fazer.")
        return 0

    theme_json = json.dumps(build_theme(), ensure_ascii=False, indent=2)
    theme_block = f'  "{THEME}": ' + indent_block(theme_json, 2).lstrip()

    # 1) THEME_DATABASE: inserir antes do "};" que fecha o objeto (antes de ITEM_HINTS)
    marker = "\n};\n\n// DICAS DO IMPOSTOR INDEXADAS"
    idx = src.find(marker)
    if idx < 0:
        print("Marcador de THEME_DATABASE não encontrado.")
        return 1
    src = src[:idx] + ",\n" + theme_block + src[idx:]

    # 2) PARES: inserir antes do "};" que fecha PARES
    marker2 = "\n};\n\n// BANCO DE PERGUNTAS"
    idx2 = src.find(marker2)
    if idx2 < 0:
        print("Marcador de PARES não encontrado.")
        return 1
    pares_json = json.dumps(PARES_BIBLICOS, ensure_ascii=False, indent=2)
    pares_block = f'  "{THEME}": ' + indent_block(pares_json, 2).lstrip()
    src = src[:idx2] + ",\n" + pares_block + src[idx2:]

    src = src.replace("Suporte a todos os 15 temas", "Suporte a todos os 16 temas", 1)

    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"Inseridos {len(build_items())} personagens e {len(PARES_BIBLICOS)} pares.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
