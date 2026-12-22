-- Omit "InteractionID", or pass NULL, to list all rows.
-- Pass a cursor name and FETCH from it in the same transaction.
CREATE OR REPLACE PROCEDURE public."Interaction_Read"(
    IN "InteractionID" integer DEFAULT NULL,
    INOUT result refcursor DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    OPEN result FOR
        SELECT interaction.*
        FROM public."Interaction" AS interaction
        WHERE $1 IS NULL OR interaction."InteractionID" = $1
        ORDER BY interaction."InteractionID";
END;
$$;
