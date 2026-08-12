# R.E.I. — Bitácora de trabajo

**Proyecto:** R.E.I. — Red Educativa Inteligente
**Responsable:** Daniel Jimenez

---

## 11/08/2026

**Actividad:** Instalación del sistema operativo.

**Resultado:**
Se instala el sistema operativo en una nueva tarjeta SD. Se decide cambiar el sistema operativo de Debian a Ubuntu Server, debido a la facilidad de implementación y a la disponibilidad de documentación para su configuración y mantenimiento.

Durante la instalación se deja habilitada la conexión mediante Wi-Fi como alternativa para futuras tareas de administración y comunicación SSH. Para la implementación final del prototipo se establece como objetivo utilizar únicamente la conexión Ethernet por cable.

**Problemas:**
La instalación anterior presentó problemas asociados a la tarjeta SD utilizada, por lo que fue necesario iniciar nuevamente el proceso con una nueva tarjeta.

**Solución:**
Se utiliza una nueva tarjeta SD y se realiza una instalación limpia de Ubuntu Server.

**Pendientes:**

* Verificar y documentar la configuración completa del servidor.
* Preparar el entorno de ejecución de R.E.I.
* Configurar los servicios necesarios para el PMV.
* Deshabilitar el Wi-Fi para la implementación final, una vez validado el funcionamiento mediante Ethernet.

---

## 10/08/2026

**Actividad:** Subir la página web final al servidor Raspberry Pi.

**Resultado:**
La Raspberry Pi no inicia correctamente. Se realiza una revisión general del funcionamiento del dispositivo, incluyendo el cableado y la comunicación con la red. No se logra establecer conexión mediante SSH.

Posteriormente, se conecta la Raspberry Pi directamente a un monitor para realizar una revisión local. Se identifica que el dispositivo no reconoce correctamente la tarjeta SD que contiene el sistema operativo.

Se intenta acceder al contenido de la tarjeta SD desde otro equipo para recuperar o restablecer la instalación, pero no es posible recuperar su funcionamiento.

**Problemas:**

* La Raspberry Pi no inicia correctamente.
* No se establece comunicación mediante SSH.
* La tarjeta SD no es reconocida correctamente por la Raspberry Pi.
* No fue posible recuperar la tarjeta SD.

**Solución:**
Se determina que el problema se encuentra relacionado con la tarjeta SD y se decide adquirir/utilizar una nueva tarjeta para iniciar nuevamente el proceso de configuración.

**Pendientes:**

* Instalar nuevamente el sistema operativo.
* Configurar la Raspberry Pi.
* Restaurar la estructura de almacenamiento del proyecto.
* Continuar con la implementación del PMV.

---

## 15/07/2026

**Actividad:** Creación de la página web del repositorio.

**Resultado:**
Se crea la estructura inicial de la página web para el PMV de R.E.I.

Estructura propuesta:

```text
          R.E.I.

  Red Educativa Inteligente
```

```text
    [ Buscar contenido ]
```

```text
    Matemáticas

    Programación

    Robótica

    Ciencias

    Docentes
```

```text
  Recursos recientes
```

```text
         Pie de página
```

**Problemas:**
Ninguno.

**Solución:**
Se implementa la estructura inicial de la interfaz de acuerdo con la propuesta definida para el PMV.

**Pendientes:**

* Implementar las funcionalidades de búsqueda.
* Conectar la interfaz con los contenidos almacenados.
* Implementar la sección de recursos recientes.
* Integrar la página con el servidor Raspberry Pi.

---

## 14/07/2026

**Actividad:** Creación de la carpeta y documentación del proyecto.

**Resultado:**
Se crea el documento guía del proyecto y se establece la estructura inicial de carpetas del repositorio de GitHub.

**Problemas:**
Ninguno.

**Solución:**
Se completa correctamente la actividad y se establece la estructura inicial para organizar la documentación y los archivos del proyecto.

**Pendientes:**

* Documentar el proceso de instalación y preparación del servidor.
* Documentar la configuración de los servicios.
* Documentar la estructura de almacenamiento.
* Continuar con el desarrollo del PMV.
