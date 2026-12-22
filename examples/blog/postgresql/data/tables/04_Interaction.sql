CREATE TABLE IF NOT EXISTS public."Interaction" (
    "InteractionID" integer NOT NULL,
    "UserID" integer,
    "PostID" integer,
    "Type" varchar(50),
    "Timestamp" timestamp(6) without time zone,
    CONSTRAINT "PK_Interaction" PRIMARY KEY ("InteractionID"),
    CONSTRAINT "FK_Interaction_User" FOREIGN KEY ("UserID")
        REFERENCES public."User" ("UserID"),
    CONSTRAINT "FK_Interaction_Post" FOREIGN KEY ("PostID")
        REFERENCES public."Post" ("PostID")
);
