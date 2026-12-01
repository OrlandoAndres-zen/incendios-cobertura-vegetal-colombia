# Incendios de cobertura vegetal en Colombia (2002–2025): dinámica espacio-temporal, magnitud y asociación con el fenómeno ENOS

**Autores:**
- Orlando Andrés Buitrago Reales (Universidad Nacional de Colombia, Sede de La Paz)
- Julián Andrés Maestre Santos (Universidad Nacional de Colombia, Sede de La Paz)
- Johan Armando Ceballos Canon (Universidad Nacional de Colombia, Sede de La Paz)

**Fecha de consolidación:** Diciembre de 2026.

---

## 1. Descripción general y pregunta de investigación

Este repositorio contiene el flujo reproducible de auditoría de calidad, integración geoespacial-climática y modelación estadística desarrollado para responder:

> **¿Cómo varían la frecuencia registrada, el tamaño reportado y la concentración territorial de los incendios de cobertura vegetal en Colombia (2002–2025), y cómo se asocian estas variaciones con el fenómeno El Niño-Oscilación del Sur (ENOS) y las condiciones climáticas locales?**

El análisis abarca eventos sobre diversas coberturas vegetales (bosques, pastos, cultivos, sabanas y arbustales) documentados en los registros administrativos oficiales del IDEAM. Dado que el registro institucional refleja tanto la ocurrencia física como la capacidad de reporte territorial, el estudio distingue explícitamente entre meses sin reporte y ceros probables, evitando atribuir causalidad directa sin controlar estacionalidad, heterogeneidad departamental y tendencia secular.

---

## 2. Fuentes de datos integradas

| Insumo | Fuente oficial | Cobertura y resolución | Rol en el estudio |
|---|---|---|---|
| Registros de incendios de cobertura vegetal | IDEAM — Radicado No. 20265000185571 (27 de octubre de 2026) | 2002–2025; evento individual (departamento, municipio, fecha, área afectada) | Base principal de ocurrencia y superficie afectada |
| Índice Oceánico El Niño (ONI) | NOAA Climate Prediction Center (`oni_noaa_v5.csv`) | 2002–2025; mensual / trimestres móviles centrados | Indicador oceánico continuo y clasificación de episodios ENOS |
| Reanálisis climático departamental | Reanálisis mensual satelital (`clima_depto_mes.csv`) | 1991–2025; mensual por departamento (temperatura en °C y precipitación en mm) | Climatología de referencia (1991–2020), anomalías y rezagos locales |
| Cartografía y códigos DIVIPOLA | Marco Geoestadístico Nacional (MGN DANE 2025) | Nacional; límites departamentales y municipales | Estandarización territorial, cálculo de densidad por $1.000\text{ km}^2$ y mapas coropléticos |

El detalle documental de cada fuente se encuentra en `FUENTES.md`.

---

## 3. Auditoría de calidad y hallazgos descriptivos (2002–2025)

### 3.1 Consolidación y controles de calidad (G-01 a G-10)
- **Volumen consolidado:** Se leyeron **47.529 filas** de los libros originales. Al resolver el solapamiento de 2010 conservando la serie 2010–2020 (excluyendo **2.361 filas** redundantes del libro 2002–2010), el escenario principal queda conformado por **45.168 registros** (con indicador `usar_principal` preservado en el CSV auditado).
- **Estandarización administrativa:** Se unificaron variantes de nomenclatura departamental (incluida la consolidación de `BOGOTA, D.C.` en `BOGOTA D.C.`), logrando **0 departamentos sin código DANE** en el panel de modelación. En el cruce municipal contra el MGN DANE 2025, **1.218 registros** no emparejaron código DIVIPOLA (109 sin departamento ni municipio, 11 con departamento sin municipio y casos con nombres históricos o centros poblados).
- **Integridad temporal y repeticiones:** **263 registros** carecen de mes recuperable (se incluyen en totales anuales/territoriales y se excluyen del panel mensual). No se detectaron conflictos internos entre fecha ISO-8601 y mes/año declarados (`G-02 = 0`). Se identificaron **773 repeticiones exactas posteriores** (`G-01`), evaluadas en análisis de sensibilidad.
- **Georreferenciación:** Se rescataron **1.591 coordenadas** originalmente expresadas en grados, minutos y segundos (DMS), alcanzando **1.074 registros** con coordenadas decimales plausibles dentro del territorio colombiano.

### 3.2 Distribución de superficie afectada y colas pesadas
- De los 45.168 registros principales, **41.747** reportan área positiva (> 0 ha), **2.848** registran área igual a 0 ha y **573** tienen área faltante o no interpretable.
- La superficie total acumulada asciende a **2.163.311,30 ha**, con una asimetría extrema: **mediana ($P_{50}$) = 3,00 ha**, **$P_{90}$ = 40,00 ha**, **$P_{99}$ = 750,84 ha** y **máximo = 41.079,00 ha**.
- El **10 % superior** de los eventos concentra el **91,50 %** del área total afectada, y el **1 % superior** reúne el **62,08 %**.

### 3.3 Concentración territorial
- **Por frecuencia de reportes (2002–2025):** Encabezan Cundinamarca (7.226), Huila (5.472), Antioquia (3.687), Tolima (3.420) y Boyacá (3.133).
- **Por superficie acumulada afectada:** Lideran los departamentos de la Orinoquía —Vichada (472.191,39 ha), Casanare (306.831,33 ha), Meta (194.569,15 ha) y Arauca (155.458,64 ha)— seguidos por Tolima (149.614,70 ha).
- **Por densidad territorial:** En el territorio continental destacan Cundinamarca ($323,41\text{ reg.}/1.000\text{ km}^2$) y Huila ($301,70\text{ reg.}/1.000\text{ km}^2$), mientras que el Archipiélago de San Andrés, Providencia y Santa Catalina registra $988,13\text{ reg.}/1.000\text{ km}^2$ por su reducida superficie insular.

---

## 4. Diseño del panel y modelación estadística (2002–2024)

1. **Panel departamento × mes y regla de cobertura ($K$):** Sobre la rejilla completa de 33 entidades territoriales (9.504 celdas en 2002–2025; 9.108 en la ventana climática 2002–2024), se aplica la regla $K = 6$ (un mes sin reportes se codifica como cero probable si el departamento reportó en al menos 6 meses de ese mismo año; de lo contrario se mantiene como ausente). Con umbral de cobertura $\ge 45\,\%$, se seleccionan **11 departamentos** (*Antioquia, Bogotá D.C., Boyacá, Cauca, Cundinamarca, Huila, Norte de Santander, Risaralda, Santander, Tolima y Valle del Cauca*), conformando una muestra principal de **$n = 2.216$ celdas** (**29.320 eventos reportados**).
2. **Modelos Binomiales Negativos:** Ante la fuerte sobredispersión del modelo Poisson ($\chi^2/\text{gl} = 14,74$; $\text{AIC}_{\text{Poisson}} = 31.371,42$ vs. $\text{AIC}_{\text{NB}} = 13.158,47$), se estiman regresiones Binomiales Negativas con interacciones departamento × mes, tendencia lineal $t$ y errores estándar agrupados por año:
   - **Modelo M1 (solo ONI rezagado 1 mes):** $\text{RR} = \mathbf{1,66}$ por cada $+1\,^\circ\text{C}$ en $\text{ONI}_{t-1}$ (IC 95 %: $1,40 - 1,97$). Validado mediante *bootstrap* de bloques anuales (500 réplicas: $\text{RR}_{\text{mediana}} = 1,61$; IC 95 %: $1,39 - 1,91$).
   - **Modelo M2 (ONI + clima local departamental):** Al incorporar anomalía de temperatura del mes previo y precipitación acumulada de los 3 meses previos (sin multicolinealidad, $\text{VIF} < 2,0$), el efecto directo de $\text{ONI}_{t-1}$ mantiene $\beta = 0,4050$ ($\text{RR} = \mathbf{1,50}$; IC 95 %: $1,29 - 1,74$), lo que implica un incremento de **$2,75\times$** en la tasa esperada al pasar de $\text{ONI} = -1,0\,^\circ\text{C}$ a $+1,5\,^\circ\text{C}$.
   - **Modelo por fases ENOS ($t-1$):** Frente a condiciones Neutrales, la fase **La Niña** reduce la tasa de incendios en más de la mitad ($\text{RR} = \mathbf{0,40}$; IC 95 %: $0,29 - 0,55$; $p < 0,0001$), mientras **El Niño** muestra $\text{RR} = 1,24$ (IC 95 %: $0,99 - 1,56$; $p = 0,065$).
3. **Análisis de sensibilidad:** Todas las estimaciones son estables al excluir Bogotá D.C. ($\text{RR}_{M2} = 1,54$), excluir el año extremo 2024 ($\text{RR}_{M2} = 1,46$), eliminar repeticiones exactas ($\text{RR}_{M2} = 1,49$), variar $K \in \{4, 6, 8\}$ y modificar el umbral de cobertura departamental ($35\,\%$ a $50\,\%$).

---

## 5. Estructura del proyecto y ejecución reproducible

### Requisitos
- Python 3.10 o superior.
- Instalar dependencias:
  ```bash
  python -m pip install -r requirements.txt