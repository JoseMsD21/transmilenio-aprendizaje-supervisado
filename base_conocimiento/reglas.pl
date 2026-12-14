% =====================================================================
% BASE DE CONOCIMIENTO - REGLAS (logica de primer orden, forma de Horn)
% Cabeza :- cuerpo.  Las variables empiezan en mayuscula.
% "not" es negacion por falla; "!=" es desigualdad.
% El motor (src/motor_reglas.py) aplica encadenamiento hacia adelante
% hasta que no se deriven hechos nuevos (punto fijo).
% =====================================================================

% R1. Dos estaciones contiguas de una troncal estan conectadas (ida).
conectado(X, Y, T) :- siguiente(X, Y, T).

% R2. Los buses circulan en ambos sentidos (vuelta).
conectado(Y, X, T) :- siguiente(X, Y, T).

% R3. Una estacion es accesible si existe y no esta cerrada.
accesible(X) :- estacion(X, T, CX, CY), not cerrada(X).

% R4. La continuidad de corredores es simetrica.
continua(T2, T1) :- continua(T1, T2).

% R5. En una estacion compartida por dos troncales se puede transbordar
%     si la estacion esta abierta y las troncales no son el mismo corredor.
transbordo(X, T1, T2) :- estacion(X, T1, A, B), estacion(X, T2, C, D), T1 != T2, accesible(X), not continua(T1, T2).

% R6. Si las troncales son un mismo corredor, el cambio es directo (sin costo).
cambio_directo(X, T1, T2) :- estacion(X, T1, A, B), estacion(X, T2, C, D), T1 != T2, continua(T1, T2).

% R7. Un viaje solo puede empezar o terminar en una estacion accesible.
punto_valido(X) :- accesible(X).
