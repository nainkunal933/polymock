CREATE OR ALTER PROCEDURE [dbo].[User_Create]
    @UserID INT,
    @Username NVARCHAR(50) = NULL,
    @Email NVARCHAR(255) = NULL,
    @FirstName NVARCHAR(100) = NULL,
    @LastName NVARCHAR(100) = NULL,
    @Bio NVARCHAR(MAX) = NULL,
    @ProfilePicture NVARCHAR(255) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    INSERT INTO [dbo].[User] ([UserID], [Username], [Email], [FirstName], [LastName], [Bio], [ProfilePicture])
    OUTPUT INSERTED.[UserID], INSERTED.[Username], INSERTED.[Email], INSERTED.[FirstName], INSERTED.[LastName], INSERTED.[Bio], INSERTED.[ProfilePicture]
    VALUES (@UserID, @Username, @Email, @FirstName, @LastName, @Bio, @ProfilePicture);
END;
