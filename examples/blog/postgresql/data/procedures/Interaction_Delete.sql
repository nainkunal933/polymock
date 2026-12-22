CREATE OR REPLACE PROCEDURE public."Interaction_Delete"(
    INOUT "InteractionID" integer
)
LANGUAGE plpgsql
AS $$
BEGIN
    DELETE FROM public."Interaction" AS interaction
    WHERE interaction."InteractionID" = $1
    RETURNING interaction."InteractionID" INTO "InteractionID";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Interaction was not found.';
    END IF;
END;
$$;
