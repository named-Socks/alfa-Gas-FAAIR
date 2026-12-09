"""Controlador reutilizable de filtros de zona en cascada bidireccional.

Mantiene coherencia estricta entre Estado, Ciudad/Municipio, Colonia y Calle
usando el catálogo geográfico en caché de BaseDatosLocal:
- Hacia abajo: elegir Estado filtra Ciudad, Colonia y Calle; elegir Ciudad filtra
  Colonia y Calle; elegir Colonia filtra Calle.
- Hacia arriba (autocompletado): elegir Ciudad, Colonia o Calle sin haber elegido
  los niveles superiores autocompleta los padres cuando son únicos en la BD, o
  acota las opciones de los padres a los que realmente contienen esa selección.
"""


class ControladorFiltrosZona:
    DEFAULT_ESTADO = "Estado: Todos"
    DEFAULT_MUNICIPIO = "Ciudad: Todas"
    DEFAULT_COLONIA = "Colonia: Todas"
    DEFAULT_CALLE = "Calle: Todas"

    def __init__(
        self,
        db,
        combo_estado,
        combo_municipio,
        combo_colonia,
        combo_calle=None,
        on_change=None,
    ):
        self.db = db
        self.combo_estado = combo_estado
        self.combo_municipio = combo_municipio
        self.combo_colonia = combo_colonia
        self.combo_calle = combo_calle
        self.on_change = on_change
        self._bloqueando = False

        self.combo_estado.configure(command=self._al_cambiar_estado)
        self.combo_municipio.configure(command=self._al_cambiar_municipio)
        self.combo_colonia.configure(command=self._al_cambiar_colonia)
        if self.combo_calle is not None:
            self.combo_calle.configure(command=self._al_cambiar_calle)

    def _valor_activo(self, combo, default_txt):
        if combo is None:
            return None
        val = (combo.get() or "").strip()
        if not val or val == default_txt:
            return None
        return val

    def recargar(self, forzar=False):
        """Carga/sincroniza los catálogos en todos los combos respetando la selección actual."""
        catalogo = self.db.obtener_catalogo_zonas(forzar=forzar)
        self._sincronizar_opciones(catalogo)

    def limpiar(self, notificar=True):
        """Restablece todos los filtros de zona a su estado inicial."""
        self._bloqueando = True
        try:
            self.combo_estado.set(self.DEFAULT_ESTADO)
            self.combo_municipio.set(self.DEFAULT_MUNICIPIO)
            self.combo_colonia.set(self.DEFAULT_COLONIA)
            if self.combo_calle is not None:
                self.combo_calle.set(self.DEFAULT_CALLE)
            catalogo = self.db.obtener_catalogo_zonas()
            self._sincronizar_opciones(catalogo)
        finally:
            self._bloqueando = False
        if notificar and self.on_change:
            self.on_change()

    def _al_cambiar_estado(self, _val):
        if self._bloqueando:
            return
        self._bloqueando = True
        try:
            catalogo = self.db.obtener_catalogo_zonas()
            est = self._valor_activo(self.combo_estado, self.DEFAULT_ESTADO)
            if est is None:
                self.combo_municipio.set(self.DEFAULT_MUNICIPIO)
                self.combo_colonia.set(self.DEFAULT_COLONIA)
                if self.combo_calle is not None:
                    self.combo_calle.set(self.DEFAULT_CALLE)
            else:
                # Si la ciudad/colonia/calle actual no pertenece al nuevo estado, se limpia
                mun = self._valor_activo(self.combo_municipio, self.DEFAULT_MUNICIPIO)
                if mun and mun not in catalogo["municipios_por_estado"].get(est, {}):
                    self.combo_municipio.set(self.DEFAULT_MUNICIPIO)
                    self.combo_colonia.set(self.DEFAULT_COLONIA)
                    if self.combo_calle is not None:
                        self.combo_calle.set(self.DEFAULT_CALLE)
                else:
                    col = self._valor_activo(self.combo_colonia, self.DEFAULT_COLONIA)
                    if col and not self._existe_combinacion_geo(catalogo, est, mun, col):
                        self.combo_colonia.set(self.DEFAULT_COLONIA)
                        if self.combo_calle is not None:
                            self.combo_calle.set(self.DEFAULT_CALLE)
                    elif self.combo_calle is not None:
                        calle = self._valor_activo(self.combo_calle, self.DEFAULT_CALLE)
                        if calle and not self._existe_combinacion_calle(catalogo, est, mun, col, calle):
                            self.combo_calle.set(self.DEFAULT_CALLE)

            self._sincronizar_opciones(catalogo)
        finally:
            self._bloqueando = False
        if self.on_change:
            self.on_change()

    def _al_cambiar_municipio(self, _val):
        if self._bloqueando:
            return
        self._bloqueando = True
        try:
            catalogo = self.db.obtener_catalogo_zonas()
            est = self._valor_activo(self.combo_estado, self.DEFAULT_ESTADO)
            mun = self._valor_activo(self.combo_municipio, self.DEFAULT_MUNICIPIO)

            if mun is None:
                self.combo_colonia.set(self.DEFAULT_COLONIA)
                if self.combo_calle is not None:
                    self.combo_calle.set(self.DEFAULT_CALLE)
            else:
                # Autocompletar estado si no estaba seleccionado y es único en la BD
                if est is None:
                    estados_match = sorted(
                        {e for e, m, _ in catalogo["relaciones_geo"] if m == mun and e}
                    )
                    if len(estados_match) == 1:
                        est = estados_match[0]
                        self.combo_estado.set(est)

                col = self._valor_activo(self.combo_colonia, self.DEFAULT_COLONIA)
                if col and not self._existe_combinacion_geo(catalogo, est, mun, col):
                    self.combo_colonia.set(self.DEFAULT_COLONIA)
                    if self.combo_calle is not None:
                        self.combo_calle.set(self.DEFAULT_CALLE)
                elif self.combo_calle is not None:
                    calle = self._valor_activo(self.combo_calle, self.DEFAULT_CALLE)
                    if calle and not self._existe_combinacion_calle(catalogo, est, mun, col, calle):
                        self.combo_calle.set(self.DEFAULT_CALLE)

            self._sincronizar_opciones(catalogo)
        finally:
            self._bloqueando = False
        if self.on_change:
            self.on_change()

    def _al_cambiar_colonia(self, _val):
        if self._bloqueando:
            return
        self._bloqueando = True
        try:
            catalogo = self.db.obtener_catalogo_zonas()
            est = self._valor_activo(self.combo_estado, self.DEFAULT_ESTADO)
            mun = self._valor_activo(self.combo_municipio, self.DEFAULT_MUNICIPIO)
            col = self._valor_activo(self.combo_colonia, self.DEFAULT_COLONIA)

            if col is None:
                if self.combo_calle is not None:
                    self.combo_calle.set(self.DEFAULT_CALLE)
            else:
                coincidencias = [
                    (e, m)
                    for e, m, c in catalogo["relaciones_geo"]
                    if c == col and (est is None or e == est) and (mun is None or m == mun)
                ]
                estados_match = sorted({e for e, _ in coincidencias if e})
                municipios_match = sorted({m for _, m in coincidencias if m})

                if est is None and len(estados_match) == 1:
                    est = estados_match[0]
                    self.combo_estado.set(est)
                if mun is None and len(municipios_match) == 1:
                    mun = municipios_match[0]
                    self.combo_municipio.set(mun)

                if self.combo_calle is not None:
                    calle = self._valor_activo(self.combo_calle, self.DEFAULT_CALLE)
                    if calle and not self._existe_combinacion_calle(catalogo, est, mun, col, calle):
                        self.combo_calle.set(self.DEFAULT_CALLE)

            self._sincronizar_opciones(catalogo)
        finally:
            self._bloqueando = False
        if self.on_change:
            self.on_change()

    def _al_cambiar_calle(self, _val):
        if self._bloqueando:
            return
        self._bloqueando = True
        try:
            catalogo = self.db.obtener_catalogo_zonas()
            est = self._valor_activo(self.combo_estado, self.DEFAULT_ESTADO)
            mun = self._valor_activo(self.combo_municipio, self.DEFAULT_MUNICIPIO)
            col = self._valor_activo(self.combo_colonia, self.DEFAULT_COLONIA)
            calle = self._valor_activo(self.combo_calle, self.DEFAULT_CALLE)

            if calle is not None:
                coincidencias = [
                    (e, m, c)
                    for e, m, c, ca in catalogo["relaciones_calles"]
                    if ca == calle
                    and (est is None or e == est)
                    and (mun is None or m == mun)
                    and (col is None or c == col)
                ]
                estados_match = sorted({e for e, _, _ in coincidencias if e})
                municipios_match = sorted({m for _, m, _ in coincidencias if m})
                colonias_match = sorted({c for _, _, c in coincidencias if c})

                if est is None and len(estados_match) == 1:
                    self.combo_estado.set(estados_match[0])
                if mun is None and len(municipios_match) == 1:
                    self.combo_municipio.set(municipios_match[0])
                if col is None and len(colonias_match) == 1:
                    self.combo_colonia.set(colonias_match[0])

            self._sincronizar_opciones(catalogo)
        finally:
            self._bloqueando = False
        if self.on_change:
            self.on_change()

    @staticmethod
    def _existe_combinacion_geo(catalogo, est, mun, col):
        for e, m, c in catalogo["relaciones_geo"]:
            if (est is None or e == est) and (mun is None or m == mun) and (col is None or c == col):
                return True
        return False

    @staticmethod
    def _existe_combinacion_calle(catalogo, est, mun, col, calle):
        for e, m, c, ca in catalogo["relaciones_calles"]:
            if (
                (est is None or e == est)
                and (mun is None or m == mun)
                and (col is None or c == col)
                and (calle is None or ca == calle)
            ):
                return True
        return False

    def _sincronizar_opciones(self, catalogo):
        """Actualiza las listas de los 4 combos con total coherencia respecto a la BD."""
        est = self._valor_activo(self.combo_estado, self.DEFAULT_ESTADO)
        mun = self._valor_activo(self.combo_municipio, self.DEFAULT_MUNICIPIO)
        col = self._valor_activo(self.combo_colonia, self.DEFAULT_COLONIA)
        calle = self._valor_activo(self.combo_calle, self.DEFAULT_CALLE)

        rel_geo = catalogo["relaciones_geo"]
        rel_calles = catalogo["relaciones_calles"]

        # Estados disponibles (si hay filtros inferiores sin estado elegido, acota a estados coherentes)
        if calle is not None:
            estados = sorted(
                {
                    e
                    for e, m, c, ca in rel_calles
                    if e
                    and ca == calle
                    and (mun is None or m == mun)
                    and (col is None or c == col)
                }
            )
        elif col is not None or mun is not None:
            estados = sorted(
                {
                    e
                    for e, m, c in rel_geo
                    if e
                    and (mun is None or m == mun)
                    and (col is None or c == col)
                }
            )
        else:
            estados = sorted(catalogo["estados_ids"].keys())

        # Ciudades disponibles (filtradas por estado y, si aplica, por colonia/calle)
        if calle is not None:
            municipios = sorted(
                {
                    m
                    for e, m, c, ca in rel_calles
                    if m
                    and ca == calle
                    and (est is None or e == est)
                    and (col is None or c == col)
                }
            )
        else:
            municipios = sorted(
                {
                    m
                    for e, m, c in rel_geo
                    if m
                    and (est is None or e == est)
                    and (col is None or c == col)
                }
            )

        # Colonias disponibles (filtradas por estado, ciudad y, si aplica, por calle)
        if calle is not None:
            colonias = sorted(
                {
                    c
                    for e, m, c, ca in rel_calles
                    if c
                    and ca == calle
                    and (est is None or e == est)
                    and (mun is None or m == mun)
                }
            )
        else:
            colonias = sorted(
                {
                    c
                    for e, m, c in rel_geo
                    if c
                    and (est is None or e == est)
                    and (mun is None or m == mun)
                }
            )

        self.combo_estado.configure(values=[self.DEFAULT_ESTADO] + estados)
        self.combo_municipio.configure(values=[self.DEFAULT_MUNICIPIO] + municipios)
        self.combo_colonia.configure(values=[self.DEFAULT_COLONIA] + colonias)

        if self.combo_calle is not None:
            calles = sorted(
                {
                    ca
                    for e, m, c, ca in rel_calles
                    if ca
                    and (est is None or e == est)
                    and (mun is None or m == mun)
                    and (col is None or c == col)
                }
            )
            self.combo_calle.configure(values=[self.DEFAULT_CALLE] + calles)
