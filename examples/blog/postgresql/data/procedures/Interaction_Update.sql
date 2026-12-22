-- Replaces all non-key fields; pass NULL explicitly to clear a nullable field.
CREATE OR REPLACE PROCEDURE public."Interaction_Update"(
    INOUT "InteractionID" integer,
    INOUT "UserID" integer,
    INOUT "PostID" integer,
    INOUT "Type" varchar,
    INOUT "Timestamp" timestamp without time zone
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE public."Interaction" AS interaction
    SET "UserID" = $2,
        "PostID" = $3,
        "Type" = $4,
        "Timestamp" = $5
    WHERE interaction."InteractionID" = $1
    RETURNING interaction.* INTO "InteractionID", "UserID", "PostID", "Type", "Timestamp";

    IF NOT FOUND THEN
        RAISE NO_DATA_FOUND USING MESSAGE = 'Interaction was not found.';
    END IF;
END;
$$;
