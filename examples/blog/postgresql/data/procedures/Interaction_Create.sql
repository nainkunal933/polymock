CREATE OR REPLACE PROCEDURE public."Interaction_Create"(
    INOUT "InteractionID" integer,
    INOUT "UserID" integer DEFAULT NULL,
    INOUT "PostID" integer DEFAULT NULL,
    INOUT "Type" varchar DEFAULT NULL,
    INOUT "Timestamp" timestamp without time zone DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public."Interaction" AS interaction ("InteractionID", "UserID", "PostID", "Type", "Timestamp")
    VALUES ($1, $2, $3, $4, $5)
    RETURNING interaction.* INTO "InteractionID", "UserID", "PostID", "Type", "Timestamp";
END;
$$;
