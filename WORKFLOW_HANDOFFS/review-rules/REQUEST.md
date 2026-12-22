# REQUEST: review-rules (method 2.2.0)

## Owner (2026-12-21), after the first trial of method 2.1.0 on a real task

> la code review funziona pero` dobbiamo trovare un modo per ridurre i giri che le facciamo fare per giungere qualche giro prima ad una conclusione di cambiamento di approccio come abbiamo appena fatto. Questo ci consente di risparmia token, tempo ed energie in generale

> dovremmo porre l'attenzione sul migliorare il metodo due criticita` con proposta di possibile soluzione: 1 - dobbiamo intercettare prima eventuali casistiche di strade intraprese che possono introdurre ulteriori nuovi bug o casi limite. Dobbiamo si generare un app facile da usare e leggibile ma deve essere quanto piu` robusta possibile. Non deve creare nuovi bug o casi non testati/trattati. Pertanto se una richiesta alla terza revizione genera nuovi errori dobbiamo trovare una nuova implementazione della feature che blocchi sul nascere il generarsi di nuovi problemi. Come abbiamo fatto in questo caso. ma voglio che la rendiamo una regola del code reviewer. Inoltre, 2 : tutte le eventuali ciricita` che non sono bloccanti ma che dai casi di test del ciclo 6 continuano a bloccarci sull'implementazione della feature a seguito della review del codice dobbiamo tenere traccia della criticita proprio come fai segnalando la cosa su github per la feature in questione e associandola al branch su cui stiamo portando la feature. La consideriamo una futura fix e ci prefissiamo di non portare un avanzamento del branch ad un layer superiore (es: env/dev su main) fin quanto tale fix non e` stata implementata. Ovviamente a seguito dell'implementazione della fix facciamo altri cicli di code review per capire se ci sono altre casistiche non trattate e devidere se continuare a fixarle sul momento oppure rimandare la cosa per essere fatta in futuro.

> rileggi tutto e dimmi cosa proponi in conclusione. Fa si che non ti contraddica tu e che il metodo non si contraddica in alcun modo.

> si, approvo la sequenza (agent-workflow 2.2.0, then the upgrade of the project, then the paused task resumes)

## The trial (a task of a project on method 2.1.0)

Ten review rounds. Findings R1-R19 fixed, R20 open; one approach change at round 5 (a shared drop-down placed on the window kept bringing defects: R5, R6, R8, R11, R12). The trial also showed contradictions of the method itself, listed in THINK.md.
