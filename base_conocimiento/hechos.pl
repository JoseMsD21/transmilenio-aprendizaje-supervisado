% =====================================================================
% BASE DE CONOCIMIENTO - HECHOS
% Red troncal simplificada de TransMilenio (Bogota) para el ejercicio.
%
% Formato (estilo Prolog / Datalog):
%   estacion(Nombre, Troncal, X, Y).
%       X = numero de carrera aproximado, Y = numero de calle aproximado
%       (calles al sur en negativo). Coordenadas APROXIMADAS a partir de la
%       nomenclatura de Bogota; sirven para la heuristica, no son GPS.
%   siguiente(EstacionA, EstacionB, Troncal).
%       EstacionB es la estacion contigua a EstacionA en esa troncal.
%   continua(TroncalA, TroncalB).
%       Las dos troncales forman un mismo corredor: cambiar entre ellas
%       no obliga a transbordar (los buses siguen derecho).
%
% Orden de estaciones: lista de estaciones de TransMilenio (Wikipedia) y
% mapa de Metro Route Atlas (2025). Ver README, seccion Fuentes.
% =====================================================================

% ---------- Troncal H: Caracas Sur (de sur a norte) ----------
estacion("Portal de Usme", h, 1, -72).
estacion("Danubio", h, 3, -64).
estacion("Molinos", h, 8, -56).
estacion("Consuelo", h, 12, -53).
estacion("Socorro", h, 13, -49).
estacion("Santa Lucia", h, 13, -45).
estacion("Calle 40 Sur", h, 12, -40).
estacion("Quiroga", h, 12, -31).
estacion("Olaya", h, 12, -24).
estacion("Restrepo", h, 12, -17).
estacion("Fucha", h, 11, -11).
estacion("Narino", h, 12, -8).
estacion("Hortua", h, 12, -1).
estacion("Hospital", h, 13, 1).

siguiente("Portal de Usme", "Danubio", h).
siguiente("Danubio", "Molinos", h).
siguiente("Molinos", "Consuelo", h).
siguiente("Consuelo", "Socorro", h).
siguiente("Socorro", "Santa Lucia", h).
siguiente("Santa Lucia", "Calle 40 Sur", h).
siguiente("Calle 40 Sur", "Quiroga", h).
siguiente("Quiroga", "Olaya", h).
siguiente("Olaya", "Restrepo", h).
siguiente("Restrepo", "Fucha", h).
siguiente("Fucha", "Narino", h).
siguiente("Narino", "Hortua", h).
siguiente("Hortua", "Hospital", h).

% ---------- Troncal A: Caracas (de sur a norte) ----------
estacion("Hospital", a, 13, 1).
estacion("Tercer Milenio", a, 14, 8).
estacion("Avenida Jimenez", a, 14, 13).
estacion("Calle 19", a, 14, 19).
estacion("Calle 22", a, 14, 22).
estacion("Calle 26", a, 14, 26).
estacion("Calle 34", a, 14, 34).
estacion("Avenida 39", a, 14, 39).
estacion("Calle 45", a, 14, 45).
estacion("Marly", a, 14, 50).
estacion("Calle 57", a, 14, 57).
estacion("Calle 63", a, 14, 63).
estacion("Flores", a, 14, 67).
estacion("Calle 72", a, 14, 72).
estacion("Calle 76", a, 15, 76).
estacion("Heroes", a, 18, 80).

siguiente("Hospital", "Tercer Milenio", a).
siguiente("Tercer Milenio", "Avenida Jimenez", a).
siguiente("Avenida Jimenez", "Calle 19", a).
siguiente("Calle 19", "Calle 22", a).
siguiente("Calle 22", "Calle 26", a).
siguiente("Calle 26", "Calle 34", a).
siguiente("Calle 34", "Avenida 39", a).
siguiente("Avenida 39", "Calle 45", a).
siguiente("Calle 45", "Marly", a).
siguiente("Marly", "Calle 57", a).
siguiente("Calle 57", "Calle 63", a).
siguiente("Calle 63", "Flores", a).
siguiente("Flores", "Calle 72", a).
siguiente("Calle 72", "Calle 76", a).
siguiente("Calle 76", "Heroes", a).

% ---------- Troncal B: Autonorte (de sur a norte) ----------
estacion("Heroes", b, 18, 80).
estacion("Calle 85", b, 18, 85).
estacion("Virrey", b, 19, 88).
estacion("Calle 100", b, 20, 100).
estacion("Calle 106", b, 21, 106).
estacion("Pepe Sierra", b, 22, 116).
estacion("Calle 127", b, 23, 127).
estacion("Prado", b, 23, 130).
estacion("Alcala", b, 24, 136).
estacion("Calle 142", b, 24, 142).
estacion("Calle 146", b, 25, 146).
estacion("Mazuren", b, 25, 151).
estacion("Calle 161", b, 26, 161).
estacion("Toberin", b, 26, 166).
estacion("Portal del Norte", b, 27, 174).
estacion("Calle 187", b, 28, 187).
estacion("Terminal", b, 28, 192).

siguiente("Heroes", "Calle 85", b).
siguiente("Calle 85", "Virrey", b).
siguiente("Virrey", "Calle 100", b).
siguiente("Calle 100", "Calle 106", b).
siguiente("Calle 106", "Pepe Sierra", b).
siguiente("Pepe Sierra", "Calle 127", b).
siguiente("Calle 127", "Prado", b).
siguiente("Prado", "Alcala", b).
siguiente("Alcala", "Calle 142", b).
siguiente("Calle 142", "Calle 146", b).
siguiente("Calle 146", "Mazuren", b).
siguiente("Mazuren", "Calle 161", b).
siguiente("Calle 161", "Toberin", b).
siguiente("Toberin", "Portal del Norte", b).
siguiente("Portal del Norte", "Calle 187", b).
siguiente("Calle 187", "Terminal", b).

% ---------- Troncal D: Calle 80 (de occidente a oriente) ----------
estacion("Portal de la 80", d, 100, 80).
estacion("Quirigua", d, 94, 80).
estacion("Carrera 90", d, 90, 80).
estacion("Avenida Cali", d, 86, 80).
estacion("Granja Carrera 77", d, 77, 80).
estacion("Minuto de Dios", d, 74, 80).
estacion("Boyaca", d, 72, 80).
estacion("Ferias", d, 69, 80).
estacion("Avenida 68", d, 68, 80).
estacion("Carrera 53", d, 53, 80).
estacion("Carrera 47", d, 47, 80).
estacion("Escuela Militar", d, 38, 80).
estacion("Polo", d, 25, 80).

siguiente("Portal de la 80", "Quirigua", d).
siguiente("Quirigua", "Carrera 90", d).
siguiente("Carrera 90", "Avenida Cali", d).
siguiente("Avenida Cali", "Granja Carrera 77", d).
siguiente("Granja Carrera 77", "Minuto de Dios", d).
siguiente("Minuto de Dios", "Boyaca", d).
siguiente("Boyaca", "Ferias", d).
siguiente("Ferias", "Avenida 68", d).
siguiente("Avenida 68", "Carrera 53", d).
siguiente("Carrera 53", "Carrera 47", d).
siguiente("Carrera 47", "Escuela Militar", d).
siguiente("Escuela Militar", "Polo", d).
% SUPUESTO (verificar en el mapa oficial): la troncal Calle 80 se une a la
% red de la Caracas y la Autonorte en Heroes.
estacion("Heroes", d, 18, 80).
siguiente("Polo", "Heroes", d).

% ---------- Troncal E: NQS Central (de sur a norte) ----------
estacion("Ricaurte", e, 30, 10).
estacion("Paloquemao", e, 30, 19).
estacion("CAD", e, 30, 24).
estacion("Avenida El Dorado", e, 30, 26).
estacion("Universidad Nacional", e, 30, 45).
estacion("Campin", e, 30, 57).
estacion("Movistar Arena", e, 30, 63).
estacion("7 de Agosto", e, 30, 66).
estacion("Avenida Chile", e, 30, 72).
estacion("NQS Calle 75", e, 30, 75).
estacion("La Castellana", e, 35, 95).

siguiente("Ricaurte", "Paloquemao", e).
siguiente("Paloquemao", "CAD", e).
siguiente("CAD", "Avenida El Dorado", e).
siguiente("Avenida El Dorado", "Universidad Nacional", e).
siguiente("Universidad Nacional", "Campin", e).
siguiente("Campin", "Movistar Arena", e).
siguiente("Movistar Arena", "7 de Agosto", e).
siguiente("7 de Agosto", "Avenida Chile", e).
siguiente("Avenida Chile", "NQS Calle 75", e).
siguiente("NQS Calle 75", "La Castellana", e).
% Enlace NQS Central - Autonorte: las rutas B26 y F26 viajan por la NQS
% Central y su siguiente parada es Heroes (Alcaldia de Bogota). Se modela
% como un enlace directo de la NQS hasta Heroes, sin paradas intermedias.
estacion("Heroes", e, 18, 80).
siguiente("NQS Calle 75", "Heroes", e).

% ---------- Troncal F: Americas, tramo Calle 13 (resumido) ----------
% SUPUESTO: se modela solo el enlace Ricaurte - Avenida Jimenez por la
% Calle 13; las estaciones intermedias se omiten para simplificar.
estacion("Ricaurte", f, 30, 10).
estacion("Avenida Jimenez", f, 14, 13).
siguiente("Ricaurte", "Avenida Jimenez", f).

% ---------- Corredores continuos (sin transbordo) ----------
continua(h, a).
continua(a, b).
continua(e, b).   % las rutas de la NQS siguen derecho por la Autonorte
