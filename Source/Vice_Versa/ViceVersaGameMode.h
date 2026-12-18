#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "ViceVersaGameMode.generated.h"

/**
 * Game mode for the Vice Versa scene map. Spawns AViceVersaPlayerCharacter at
 * VV_PlayerStart; the project default game mode is left untouched.
 */
UCLASS()
class VICE_VERSA_API AViceVersaGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AViceVersaGameMode();

	virtual void BeginPlay() override;
};
