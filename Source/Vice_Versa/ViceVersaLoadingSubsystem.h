#pragma once

#include "CoreMinimal.h"
#include "Engine/StreamableManager.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "TimerManager.h"
#include "Widgets/SWidget.h"
#include "ViceVersaLoadingSubsystem.generated.h"

class SWidget;
class UGameViewportClient;
class UViceVersaLoadingScreen;

/**
 * Owns the paper loading screen and the travel that follows it. The screen
 * goes up one moment before OpenLevel, so it covers the map load, and it
 * holds the new map for a moment before it fades out.
 */
UCLASS()
class VICE_VERSA_API UViceVersaLoadingSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Show the paper screen, warm the map file, then travel. */
	UFUNCTION(BlueprintCallable, Category = "Vice Versa")
	void TravelToMap(const FString& MapPath);

private:
	void ShowScreen();
	void BeginTravel();
	void HandleScreenFinished();
	void HandleTravelTimeout();
	void RemoveScreen();
	void HandlePostLoadMap(UWorld* LoadedWorld);

	TWeakObjectPtr<UViceVersaLoadingScreen> Screen;
	TWeakObjectPtr<UGameViewportClient> Viewport;
	TSharedPtr<SWidget> ScreenSlate;
	TSharedPtr<FStreamableHandle> WarmScreen;
	TSharedPtr<FStreamableHandle> WarmMap;
	FDelegateHandle PostLoadHandle;
	FTimerHandle TravelTimer;
	FTimerHandle TimeoutTimer;
	FString PendingMap;
	bool bTravelling = false;
};
