#include "ViceVersaPlayerCharacter.h"
#include "VVGameOptions.h"
#include "Engine/GameViewportClient.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"

#include "Blueprint/UserWidget.h"
#include "Engine/GameInstance.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/Button.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Misc/SecureHash.h"
#include "Sound/SoundBase.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/TextBlock.h"
#include "Components/WidgetComponent.h"
#include "GameFramework/SaveGame.h"
#include "UObject/UnrealType.h"
#include "ViceVersaDayNightCycle.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/SpringArmComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "ViceVersaCar.h"
#include "ViceVersaLoadingSubsystem.h"
#include "GeoReferencingSystem.h"

AViceVersaPlayerCharacter::AViceVersaPlayerCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	GetCapsuleComponent()->InitCapsuleSize(42.0f, 88.0f);

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->MaxWalkSpeed = 450.0f;
	Movement->JumpZVelocity = 520.0f;
	Movement->AirControl = 0.35f;
	Movement->BrakingDecelerationWalking = 1600.0f;
	Movement->bOrientRotationToMovement = false;
	Movement->GravityScale = 1.0f;

	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = 420.0f;
	CameraBoom->SocketOffset = FVector(0.0f, 45.0f, 65.0f);
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->bDoCollisionTest = true;

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;
	FollowCamera->SetFieldOfView(75.0f);

	// Tick after the spring arm so the check below reads its collision-shortened length.
	PrimaryActorTick.AddPrerequisite(CameraBoom, CameraBoom->PrimaryComponentTick);

	// Paper-cut body: a flat box torso and a round head, no shadow of its own.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	// Sun yellow: reads against the teal siding and the sand of the house set.
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BodyFinder(
		TEXT("/Game/ViceVersa/Materials/MI_VV_Sun.MI_VV_Sun"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> HeadFinder(
		TEXT("/Game/ViceVersa/Materials/MI_VV_Trim.MI_VV_Trim"));

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(GetCapsuleComponent());
	Body->SetStaticMesh(CubeFinder.Object);
	Body->SetRelativeLocation(FVector(0.0f, 0.0f, -25.0f));
	Body->SetRelativeScale3D(FVector(0.42f, 0.32f, 1.15f));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCastShadow(false);
	if (BodyFinder.Object)
	{
		Body->SetMaterial(0, BodyFinder.Object);
	}

	// 48 puts the 36 cm sphere on the 115 cm torso instead of 18 cm above it.
	// The head used to float, which read as a ball hovering over the body.
	Head = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Head"));
	Head->SetupAttachment(GetCapsuleComponent());
	Head->SetStaticMesh(SphereFinder.Object);
	Head->SetRelativeLocation(FVector(0.0f, 0.0f, 48.0f));
	Head->SetRelativeScale3D(FVector(0.36f));
	Head->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Head->SetCastShadow(false);
	if (HeadFinder.Object)
	{
		Head->SetMaterial(0, HeadFinder.Object);
	}

	// The inherited skeletal mesh is empty and would only add a warning.
	GetMesh()->SetVisibility(false);
}

namespace
{
	enum class EPhonePage { Lock, Home, Settings, Shop, Purchase, Storage, Keypad, CodeOptions, Calls, Directory, Person, Inbox, Thread, Compose, Recent, Wallet, PayMike, Renew, Voice, Ring, Outlets, Desk, Compare, Checkout, Receipt };
	enum class ECodeStep { Unlock, Verify, Create, Repeat };

	enum class ECallState { Idle, Dialing, Ringing, Connected };
	constexpr int32 MikeDebt = 40;
	constexpr int32 SecondsPerDay = 86400;
	const TCHAR* ContactName(int32 Peer) { return Peer==0 ? TEXT("Mike") : TEXT("VV Mobile"); }
	const TCHAR* ContactNumber(int32 Peer) { return Peer==0 ? TEXT("555-0140") : TEXT("611"); }
	const TCHAR* const LetterKeys = TEXT("ABCDEFGHIJKLMNOPQRSTUVWXYZ");
	const TCHAR* const SymbolKeys = TEXT("1234567890.,?!'-+$@#():;/%");

	struct FPhonePrefs
	{
		int32 Cash = 100;
		int32 Bank = 0;
		FString BoardingPass;
		int32 Light = 100;
		int32 Volume = 70;
		int32 Tone = 0;
		bool bFlight = false;
		bool bQuiet = false;
		FString Lock = TEXT("Palms");
		FString Home = TEXT("Marina");
		FString Owned = TEXT("Palms,Marina");
		FString Digest;
		bool bOwnMid = false, bOwnFlag = false;
		bool bSim = true;
		int32 Remaining = -1;
		bool bRepaid = false;
		bool bWelcomed = false;
		bool bMikeUnread = false;
		bool bCarrierUnread = false;
		bool bMissed = false;
		bool bCallback = false;
		FString MikeMessages;
		FString CarrierMessages;
		FString CallRecords;
		FString MikeDraft;
		FString CarrierDraft;
	};

	struct FPhonePrint
	{
		FString Key;
		FString Title;
		FString Art;
		int32 Price;
		int32 MB;
	};

	const TCHAR* const ToneNames[] = { TEXT("Bayside"), TEXT("Arcade"), TEXT("Chimes") };

	// These are in the widget's 600 x 1080 local space, including when the handset tilts.
	struct FPhoneTarget
	{
		FVector2D Position;
		FVector2D Size;
	};

	// Components belong to the pawn. Weak references keep separate PIE worlds independent.
	struct FVVOutlet
	{
		FString Title;
		FVector Center;
		double Yaw;
		bool bSimOnly;

		FVector LocalPoint(const FVector& Point) const
		{
			const FVector V=FRotator(0,Yaw,0).UnrotateVector(Point-Center);
			return FVector(-V.X,V.Y,V.Z);
		}
		bool Contains(const FVector& Point) const
		{
			const FVector V=LocalPoint(Point);
			if (V.Z<0 || V.Z>240) return false;
			return bSimOnly ? FMath::Abs(V.X)<153 && V.Y>=-265 && V.Y<-26
				: FMath::Abs(V.X)<447 && V.Y>=-285 && V.Y<288;
		}
	};

	struct FHandsetOffer
	{
		FString Key, Name, Camera, CasePath;
		int32 Price, GB, LaunchMS;
		bool bVideo;
		double Width() const { return Key==TEXT("Starter") ? 6.84 : Key==TEXT("Mid") ? 7.06 : 7.38; }
	};

	constexpr int32 SimOffer=3, PlanOffer=4;

	struct FPaperPhone
	{
		TWeakObjectPtr<USceneComponent> Rig;
		TWeakObjectPtr<UWidgetComponent> Display;
		TWeakObjectPtr<UAudioComponent> Preview;
		TWeakObjectPtr<UStaticMeshComponent> Finger;
		TWeakObjectPtr<AViceVersaDayNightCycle> Clock;
		FString Model = TEXT("Starter");
		bool bRaised = false;
		bool bInView = false;
		bool bCanSave = true;
		float Lift = 0.f;
		float PressTime = 0.f;
		float WalkSpeed = 0.f;
		float ArmLength = 0.f;
		FVector SocketOffset = FVector::ZeroVector;
		FVector TargetOffset = FVector::ZeroVector;
		bool bArmCollision = true;
		int32 DisplayMinute = -1;
		FPhonePrefs Prefs;
		TArray<FPhonePrint> Prints;
		TArray<FPhoneTarget> Targets;
		EPhonePage Page = EPhonePage::Lock;
		ECodeStep CodeStep = ECodeStep::Unlock;
		int32 Focus = 0;
		int32 Pick = 0;
		int32 CapacityGB = 16;
		bool bFromSettings = false;
		bool bRefresh = true;
		FVector2D LastMouse = FVector2D(-1, -1);
		FVector2D Tap = FVector2D(300, 900);
		FString Digits, FirstCode, Notice;

		TWeakObjectPtr<UStaticMeshComponent> Shell;
		TWeakObjectPtr<AViceVersaPlayerCharacter> Shopper;
		TArray<FVVOutlet> Stores;
		TArray<FHandsetOffer> Handsets;
		int32 Site = INDEX_NONE, Offer = 0, SimUSD = 10, Pin = 0;
		FVector MapPosition = FVector::ZeroVector;
		bool bAwaitUnlock = false;
		float LaunchTime = 0.f;
		int32 LaunchIndex = 0;

		bool InStore() const
		{
			return Shopper.IsValid() && Stores.IsValidIndex(Site) && Stores[Site].Contains(Shopper->GetActorLocation());
		}

		bool Shopping() const
		{
			return Page==EPhonePage::Desk || Page==EPhonePage::Compare || Page==EPhonePage::Checkout || Page==EPhonePage::Receipt;
		}

		bool OwnsModel(int32 Index) const
		{
			return Index==0 || (Index==1 ? Prefs.bOwnMid : Prefs.bOwnFlag);
		}

		int32 Price() const
		{
			if (Offer==SimOffer) return SimUSD;
			if (Offer==PlanOffer) return Rate;
			return OwnsModel(Offer) ? 0 : Handsets[Offer].Price;
		}

		const FHandsetOffer* Equipped() const
		{
			return Handsets.FindByPredicate([this](const FHandsetOffer& H){return H.Key==Model;});
		}

		int32 Rate = 40;
		int32 TermDays = 30;
		double ServiceFraction = 0.;
		uint32 PlayWorld = 0;
		float Autosave = 0.f;
		float IntroDelay = 1.4f;
		int32 Peer = 0;
		int32 Offset = 0;
		bool bSymbols = false;
		ECallState Line = ECallState::Idle;
		float CallTime = 0.f;
		float CallbackDelay = 3.0f;
		float ChimeIn = 0.f;
		FString Caption;
		TWeakObjectPtr<UAudioComponent> CallAudio;

		const TCHAR* Blocked() const
		{
			if (!Prefs.bSim) return TEXT("No SIM installed");
			if (Prefs.bFlight) return TEXT("Airplane mode is on");
			if (Prefs.Remaining<=0) return TEXT("Renew in Wallet");
			return nullptr;
		}

		FString Coverage() const
		{
			if (!Prefs.bSim) return TEXT("No SIM");
			if (Prefs.Remaining<=0) return TEXT("Payment due");
			const int32 Days = Prefs.Remaining / SecondsPerDay;
			const int32 Hours = (Prefs.Remaining/3600)%24;
			if (Days>0) return FString::Printf(TEXT("%dd %dh left"),Days,Hours);
			return FString::Printf(TEXT("%dh %dm left"),Hours,(Prefs.Remaining/60)%60);
		}

		FString Now() const
		{
			const int32 M = Clock.IsValid() ? FMath::FloorToInt(Clock->GetTimeOfDay()*60.f) : 0;
			return FString::Printf(TEXT("%02d:%02d"),M/60,M%60);
		}

		FString& History(FPhonePrefs& S) const { return Peer==0 ? S.MikeMessages : S.CarrierMessages; }
		FString& Draft(FPhonePrefs& S) const { return Peer==0 ? S.MikeDraft : S.CarrierDraft; }
		bool& Unread(FPhonePrefs& S) const { return Peer==0 ? S.bMikeUnread : S.bCarrierUnread; }

		void Open(EPhonePage Next, int32 Index = 0)
		{
			LaunchTime=0.f;
			Page = Next;
			Focus = Index;
			Notice.Reset();
			Digits.Reset();
			FirstCode.Reset();
			bRefresh = true;
		}

		bool Owns(const FPhonePrint& Print) const
		{
			return (TEXT(",") + Prefs.Owned + TEXT(",")).Contains(TEXT(",") + Print.Key + TEXT(","));
		}

		int32 Lookup(const FString& Key) const
		{
			return FMath::Max(0, Prints.IndexOfByPredicate([&Key](const FPhonePrint& Item) { return Item.Key == Key; }));
		}

		int64 UsedMB() const
		{
			int64 Total = 32; // 12 MB for settings and wallpapers, 20 MB for the four communication and wallet apps.
			for (const FPhonePrint& Item : Prints)
			{
				if (Owns(Item)) Total += Item.MB;
			}
			return Total;
		}
	};

	// The loaded editor module may still own sessions with the pre-patch layout.
	auto& RetailSessions()
	{
		static TMap<TWeakObjectPtr<AViceVersaPlayerCharacter>, FPaperPhone> Sessions;
		return Sessions;
	}
	const TCHAR* PhoneSlot = TEXT("VV_Phone");
	const TCHAR* PhoneSavePath = TEXT("/Game/ViceVersa/Phone/BP_PhoneSave.BP_PhoneSave_C");

	template <typename Prop, typename Value>
	bool PhoneField(USaveGame* Save, const TCHAR* Name, Value& Data, bool bWrite)
	{
		const Prop* Property = FindFProperty<Prop>(Save->GetClass(), Name);
		if (!Property) return false;
		if (bWrite) Property->SetPropertyValue_InContainer(Save, Data);
		else Data = Property->GetPropertyValue_InContainer(Save);
		return true;
	}

	bool PhoneFields(USaveGame* Save, FPaperPhone& Phone, bool bWrite)
	{
		FPhonePrefs& S = Phone.Prefs;
		return PhoneField<FStrProperty>(Save, TEXT("EquippedModel"), Phone.Model, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("PhoneRaised"), Phone.bRaised, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("CashUSD"), S.Cash, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("BankUSD"), S.Bank, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("BoardingPass"), S.BoardingPass, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("BrightnessPct"), S.Light, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("VolumePct"), S.Volume, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("RingtoneIndex"), S.Tone, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("AirplaneMode"), S.bFlight, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("DoNotDisturb"), S.bQuiet, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("LockWallpaper"), S.Lock, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("HomeWallpaper"), S.Home, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("OwnedWallpapers"), S.Owned, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("OwnsMid"), S.bOwnMid, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("OwnsFlagship"), S.bOwnFlag, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("SimInstalled"), S.bSim, bWrite)
			&& PhoneField<FIntProperty>(Save, TEXT("ServiceSecondsLeft"), S.Remaining, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("MikeRepaid"), S.bRepaid, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("MikeWelcomed"), S.bWelcomed, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("MikeUnread"), S.bMikeUnread, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("CarrierUnread"), S.bCarrierUnread, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("MissedCall"), S.bMissed, bWrite)
			&& PhoneField<FBoolProperty>(Save, TEXT("MikeCallback"), S.bCallback, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("MikeMessages"), S.MikeMessages, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("CarrierMessages"), S.CarrierMessages, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("CallRecords"), S.CallRecords, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("MikeDraft"), S.MikeDraft, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("CarrierDraft"), S.CarrierDraft, bWrite)
			&& PhoneField<FStrProperty>(Save, TEXT("PasscodeDigest"), S.Digest, bWrite);
	}

	USaveGame* PhoneRecord()
	{
		UClass* Schema = LoadClass<USaveGame>(nullptr, PhoneSavePath);
		if (!Schema) return nullptr;
		USaveGame* Record = UGameplayStatics::DoesSaveGameExist(PhoneSlot, 0)
			? UGameplayStatics::LoadGameFromSlot(PhoneSlot, 0)
			: UGameplayStatics::CreateSaveGameObject(Schema);
		return Record && Record->IsA(Schema) ? Record : nullptr;
	}

	void ReadPhone(FPaperPhone& Phone)
	{
		USaveGame* Record = PhoneRecord();
		if (!Record || !PhoneFields(Record, Phone, false)
			|| (Phone.Model != TEXT("Starter") && Phone.Model != TEXT("Mid") && Phone.Model != TEXT("Flagship")))
		{
			Phone = FPaperPhone();
			Phone.bCanSave = false;
			UE_LOG(LogTemp, Warning, TEXT("VV phone slot unreadable. Preserving original data."));
			return;
		}
		Phone.Prefs.Light = FMath::Clamp(Phone.Prefs.Light, 20, 100);
		Phone.Prefs.Volume = FMath::Clamp(Phone.Prefs.Volume, 0, 100);
		Phone.Prefs.Tone = FMath::Clamp(Phone.Prefs.Tone, 0, 2);
		UE_LOG(LogTemp, Log, TEXT("VV phone loaded %s raised=%d"), *Phone.Model, Phone.bRaised);
	}

	bool WritePhone(FPaperPhone& Phone)
	{
		if (!Phone.bCanSave) return false;
		USaveGame* Record = PhoneRecord();
		if (Record && PhoneFields(Record, Phone, true) && UGameplayStatics::SaveGameToSlot(Record, PhoneSlot, 0))
		{
			return true;
		}
		UE_LOG(LogTemp, Warning, TEXT("VV phone save failed"));
		return false;
	}

	// The inventory and its charge always go into the same record in one write.
	bool CommitPrefs(FPaperPhone& Phone, const FPhonePrefs& Next)
	{
		const FPhonePrefs Before = Phone.Prefs;
		Phone.Prefs = Next;
		Phone.bRefresh = true;
		if (WritePhone(Phone)) return true;
		Phone.Prefs = Before;
		Phone.Notice = TEXT("Could not save");
		return false;
	}

	const TCHAR* VoiceLine(const FString& Clip)
	{
		if (Clip==TEXT("MikeDue")) return TEXT("Yo, you got my text? I spotted you forty bucks for that SIM.");
		if (Clip==TEXT("MikePaid")) return TEXT("Hey, we're square! Thanks for getting me back.");
		if (Clip==TEXT("MikeBack")) return TEXT("Yo! You wanted me to call?");
		if (Clip==TEXT("MikePlan")) return TEXT("I covered the first month. Check your Wallet before the next bill hits.");
		if (Clip==TEXT("MikeWallet")) return TEXT("Just hit Pay Mike in your Wallet. No rush, man.");
		if (Clip==TEXT("MikeClear")) return TEXT("You paid me back already. We're good!");
		if (Clip==TEXT("CarrierHi")) return TEXT("Welcome to Vice Versa Mobile. How can we help?");
		if (Clip==TEXT("CarrierBill")) return TEXT("Your line is active. Your Wallet shows the price and time left.");
		if (Clip==TEXT("CarrierPlan")) return TEXT("Your plan includes calls, texts and data. Renew in Wallet to stay connected.");
		return TEXT("");
	}

	// Text records use one line each. The keypad alphabet excludes the field separator.
	void AddRecord(FString& History, const FString& Entry)
	{
		if (!History.IsEmpty()) History += TEXT("\n");
		History += Entry;
	}

	void AddText(const FPaperPhone& P, FString& Book, const FString& Author, const FString& Body)
	{
		AddRecord(Book,Author+TEXT("   ")+P.Now()+TEXT("|")+Body);
	}

	void PlayCue(FPaperPhone& P, const FString& Tag, bool bAlert = false)
	{
		if ((bAlert && P.Prefs.bQuiet) || P.Prefs.Volume==0 || !P.Clock.IsValid()) return;
		const FString Name = Tag==TEXT("Ring") ? FString(TEXT("S_Ring_"))+ToneNames[P.Prefs.Tone] : TEXT("S_Phone_")+Tag;
		const FString Path = FString::Printf(TEXT("/Game/ViceVersa/Phone/%s.%s"),*Name,*Name);
		if (USoundBase* Sound = LoadObject<USoundBase>(nullptr,*Path))
		{
			const float Level = P.Prefs.Volume*.01f;
			if (Tag==TEXT("Text")) UGameplayStatics::PlaySound2D(P.Clock.Get(),Sound,Level);
			else
			{
				if (P.CallAudio.IsValid()) P.CallAudio->Stop();
				const float Pitch = Tag.StartsWith(TEXT("Mike")) ? 1.14f : 1.f;
				P.CallAudio = UGameplayStatics::SpawnSound2D(P.Clock.Get(),Sound,Level,Pitch);
			}
		}
	}

	void Speak(FPaperPhone& P, const FString& Tag)
	{
		P.Caption = VoiceLine(Tag);
		PlayCue(P,Tag);
		P.bRefresh = true;
	}

	void CallRecord(FPaperPhone& P, const TCHAR* Result)
	{
		AddRecord(P.Prefs.CallRecords,FString::Printf(TEXT("%s   %s|%s"),*P.Now(),Result,ContactName(P.Peer)));
		WritePhone(P);
	}

	void EndLine(FPaperPhone& P, bool bMissed = false)
	{
		if (P.Line==ECallState::Idle) return;
		if (P.CallAudio.IsValid()) P.CallAudio->Stop();
		if (P.Line==ECallState::Ringing)
		{
			const int32 Previous=P.Peer;
			P.Peer = 0;
			P.Prefs.bCallback=false;
			P.Prefs.bMissed |= bMissed;
			CallRecord(P,bMissed ? TEXT("Missed") : TEXT("Declined"));
			P.Peer=Previous;
		}
		else if (P.Line==ECallState::Dialing) CallRecord(P,TEXT("Canceled"));
		else PlayCue(P,TEXT("End"));
		P.Line = ECallState::Idle;
		P.bRefresh = true;
		if (P.Page==EPhonePage::Voice || P.Page==EPhonePage::Ring) P.Open(EPhonePage::Calls);
	}

	void ConnectLine(FPaperPhone& P, bool bIncoming)
	{
		if (bIncoming) { P.Peer=0; P.Prefs.bCallback=false; }
		P.Line = ECallState::Connected;
		P.CallTime = 0;
		P.Open(EPhonePage::Voice);
		CallRecord(P,bIncoming ? TEXT("Incoming") : TEXT("Outgoing"));
		Speak(P,P.Peer==1 ? TEXT("CarrierHi") : bIncoming ? TEXT("MikeBack") : P.Prefs.bRepaid ? TEXT("MikePaid") : TEXT("MikeDue"));
	}

	void Dial(FPaperPhone& P)
	{
		if (const TCHAR* Why = P.Blocked()) { P.Notice=Why; return; }
		if (P.Line==ECallState::Ringing) { P.Peer=0; P.Open(EPhonePage::Ring); return; }
		P.Line = ECallState::Dialing;
		P.CallTime = 0;
		P.Caption = TEXT("Calling...");
		P.Open(EPhonePage::Voice);
		PlayCue(P,TEXT("Dial"));
	}

	void VisitThread(FPaperPhone& P)
	{
		P.Open(EPhonePage::Thread);
		P.Offset = 0;
		if (P.Unread(P.Prefs))
		{
			P.Unread(P.Prefs) = false;
			WritePhone(P);
		}
	}

	void SendText(FPaperPhone& P, FString Text, bool bFromDraft)
	{
		P.bRefresh=true;
		if (const TCHAR* Why=P.Blocked()) { P.Notice=Why; return; }
		Text.TrimStartAndEndInline();
		if (Text.IsEmpty()) { P.Notice=TEXT("Type a message"); return; }
		FPhonePrefs S=P.Prefs;
		FString& Book = P.History(S);
		AddText(P,Book,TEXT("You"),Text);
		FString Reply;
		if (P.Peer==1)
		{
			Reply=FString::Printf(TEXT("Active. %s. Next bill $%d. Pay in Wallet."),*P.Coverage(),P.Rate);
		}
		else if (Text.Contains(TEXT("call me")) || Text.Contains(TEXT("ring me")))
		{
			Reply=TEXT("Give me a sec. Calling you now.");
			S.bCallback = true;
		}
		else if (Text.Contains(TEXT("thanks")) || Text.Contains(TEXT("thank you")))
			Reply=TEXT("Anytime. Just keep that line on!");
		else if (Text.Contains(TEXT("sim")) || Text.Contains(TEXT("bill")) || Text.Contains(TEXT("plan")))
			Reply=TEXT("First month is covered. Open Wallet to see how long you have.");
		else if (Text.Contains(TEXT("pay")) || Text.Contains(TEXT("money")) || Text.Contains(TEXT("owe")))
			Reply=S.bRepaid ? TEXT("We're square!") : TEXT("It's $40. Tap Pay Mike in Wallet.");
		else Reply=S.bRepaid ? TEXT("All good here. Hit me up anytime.") : TEXT("Got you. Text 'call me' if you want to talk.");
		AddText(P,Book,ContactName(P.Peer),Reply);
		if (bFromDraft) P.Draft(S).Reset();
		if (CommitPrefs(P,S))
		{
			VisitThread(P);
			PlayCue(P,TEXT("Text"),true);
		}
	}

	// Match the saved preview actors to their location assets in each play world.
	void LoadRetail(AViceVersaPlayerCharacter* Player, FPaperPhone& P)
	{
		P.Shopper=Player;
		P.Prefs.bOwnMid |= P.Model==TEXT("Mid");
		P.Prefs.bOwnFlag |= P.Model==TEXT("Flagship");
		for (const TCHAR* Key : {TEXT("Starter"),TEXT("Mid"),TEXT("Flagship")})
		{
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Phone/DA_Phone_%s.DA_Phone_%s"),Key,Key);
			UObject* D=LoadObject<UObject>(nullptr,*Path);
			if (!ensure(D)) return;
			UClass* C=D->GetClass();
			const auto* Name=FindFProperty<FStrProperty>(C,TEXT("ModelName"));
			const auto* Camera=FindFProperty<FStrProperty>(C,TEXT("CameraGrade"));
			const auto* Case=FindFProperty<FObjectPropertyBase>(C,TEXT("CaseMesh"));
			const auto* Price=FindFProperty<FIntProperty>(C,TEXT("PriceUSD"));
			const auto* Storage=FindFProperty<FIntProperty>(C,TEXT("StorageGB"));
			const auto* Launch=FindFProperty<FIntProperty>(C,TEXT("LaunchMS"));
			const auto* Video=FindFProperty<FBoolProperty>(C,TEXT("VideoRecording"));
			if (!ensure(Name && Camera && Case && Price && Storage && Launch && Video)) return;
			UStaticMesh* Mesh=Cast<UStaticMesh>(Case->GetObjectPropertyValue_InContainer(D));
			if (!ensure(Mesh)) return;
			P.Handsets.Add(FHandsetOffer{Key,Name->GetPropertyValue_InContainer(D),Camera->GetPropertyValue_InContainer(D),
				Mesh->GetPathName(),FMath::Max(0,Price->GetPropertyValue_InContainer(D)),
				FMath::Max(1,Storage->GetPropertyValue_InContainer(D)),FMath::Clamp(Launch->GetPropertyValue_InContainer(D),0,2000),
				Video->GetPropertyValue_InContainer(D)});
		}
		TArray<AStaticMeshActor*> Previews;
		for (TActorIterator<AStaticMeshActor> It(Player->GetWorld()); It; ++It)
			if (It->ActorHasTag(TEXT("VV_PhoneRetail"))) Previews.Add(*It);
		for (const TCHAR* Key : {TEXT("KeyLento"),TEXT("West"),TEXT("Downtown"),TEXT("Resort"),TEXT("Civic"),TEXT("GulfWest"),TEXT("GulfEast")})
		{
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Phone/Retail/DA_Outlet_%s.DA_Outlet_%s"),Key,Key);
			UObject* D=LoadObject<UObject>(nullptr,*Path);
			if (!ensure(D)) continue;
			UClass* C=D->GetClass();
			const auto* Name=FindFProperty<FStrProperty>(C,TEXT("LocationTitle"));
			const auto* Center=FindFProperty<FStructProperty>(C,TEXT("Center"));
			const auto* Angle=FindFProperty<FNumericProperty>(C,TEXT("FacingYaw"));
			const auto* Gas=FindFProperty<FBoolProperty>(C,TEXT("SimOnly"));
			if (!ensure(Name && Center && Angle && Gas && Center->Struct==TBaseStructure<FVector>::Get())) continue;
			const FVVOutlet Shop{Name->GetPropertyValue_InContainer(D),*Center->ContainerPtrToValuePtr<FVector>(D),
				Angle->GetFloatingPointPropertyValue(Angle->ContainerPtrToValuePtr<void>(D)),Gas->GetPropertyValue_InContainer(D)};
			const FName Tag(*FString::Printf(TEXT("VV_Outlet_%s"),Key));
			for (AStaticMeshActor* Actor : Previews)
			{
				if (!Actor->ActorHasTag(Tag)) continue;
				const TCHAR* MeshPath=Shop.bSimOnly ? TEXT("/Game/ViceVersa/Phone/Retail/SM_SimWindow.SM_SimWindow")
					: TEXT("/Game/ViceVersa/Phone/Retail/SM_MobileShop.SM_MobileShop");
				UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,MeshPath);
				if (!ensure(Mesh)) break;
				auto* Component=Actor->GetStaticMeshComponent();
				if (Component->GetStaticMesh()!=Mesh) Component->SetStaticMesh(Mesh);
				Actor->SetActorLocationAndRotation(Shop.Center,FRotator(0,Shop.Yaw,0));
				P.Stores.Add(Shop);
				break;
			}
		}
		UE_LOG(LogTemp,Log,TEXT("VV Mobile loaded %d outlets, %d handsets"),P.Stores.Num(),P.Handsets.Num());
	}

	void BuyAtStore(FPaperPhone& P)
	{
		if (!P.InStore() || (P.Stores[P.Site].bSimOnly && P.Offer!=SimOffer)) return;
		FPhonePrefs S=P.Prefs;
		const int32 Cost=P.Price();
		if (S.Cash<Cost) { P.Notice=TEXT("Not enough cash"); return; }
		S.Cash-=Cost;
		const FString Before=P.Model;
		UStaticMesh* Mesh=nullptr;
		if (P.Offer==SimOffer)
		{
			// A replacement keeps the same line, debt and remaining term.
			S.bSim=true;
		}
		else if (P.Offer==PlanOffer)
		{
			if (!S.bSim) { P.Notice=TEXT("Install a SIM first"); return; }
			const int32 Seconds=P.TermDays*SecondsPerDay;
			if (S.Remaining>MAX_int32-Seconds) { P.Notice=TEXT("Plan limit reached"); return; }
			S.Remaining+=Seconds;
			AddText(P,S.CarrierMessages,TEXT("VV Mobile"),FString::Printf(TEXT("$%d received. Added %d days."),Cost,P.TermDays));
			S.bCarrierUnread=true;
		}
		else
		{
			const FHandsetOffer& H=P.Handsets[P.Offer];
			if (P.Model==H.Key) { P.Notice=TEXT("Already equipped"); return; }
			if (P.UsedMB()>int64(H.GB)*1024) { P.Notice=TEXT("Storage too small"); return; }
			Mesh=LoadObject<UStaticMesh>(nullptr,*H.CasePath);
			if (!Mesh || !P.Shell.IsValid() || !P.Display.IsValid()) { P.Notice=TEXT("Out of stock"); return; }
			S.bOwnMid |= P.Offer==1;
			S.bOwnFlag |= P.Offer==2;
			P.Model=H.Key;
		}
		if (!CommitPrefs(P,S)) { P.Model=Before; return; }
		if (Mesh)
		{
			const FHandsetOffer& H=P.Handsets[P.Offer];
			P.CapacityGB=H.GB;
			P.Shell->SetStaticMesh(Mesh);
			P.Display->SetRelativeScale3D(FVector(H.Width()/600.0));
		}
		P.Open(EPhonePage::Receipt);
	}

	void Pay(FPaperPhone& P, bool bMike)
	{
		FPhonePrefs S=P.Prefs;
		if (bMike && P.Blocked()) { P.Notice=P.Blocked(); return; }
		if (!S.bSim || S.bFlight) { P.Notice=P.Blocked(); return; }
		if (bMike ? S.bRepaid : S.Remaining>0) { P.Notice=TEXT("Already paid"); return; }
		const int32 Cost=bMike ? MikeDebt : P.Rate;
		if (S.Cash<Cost) { P.Notice=TEXT("Not enough cash"); return; }
		S.Cash-=Cost;
		if (bMike)
		{
			S.bRepaid=true;
			AddText(P,S.MikeMessages,TEXT("Mike"),TEXT("Got the $40. We're square. Thanks!"));
			S.bMikeUnread=true;
		}
		else
		{
			S.Remaining=P.TermDays*SecondsPerDay;
			AddText(P,S.CarrierMessages,TEXT("VV Mobile"),FString::Printf(TEXT("$%d received. Service restored for %d days."),P.Rate,P.TermDays));
			S.bCarrierUnread=true;
		}
		if (CommitPrefs(P,S))
		{
			P.Open(EPhonePage::Wallet);
			PlayCue(P,TEXT("Text"),true);
		}
	}

	void SaveLineAtExit(UWorld* World)
	{
		if (!World) return;
		for (auto& Entry : RetailSessions())
		{
			FPaperPhone& P=Entry.Value;
			if (P.PlayWorld==0 || P.PlayWorld!=World->GetUniqueID()) continue;
			if (WritePhone(P))
			{
				P.PlayWorld=0;
				UE_LOG(LogTemp,Log,TEXT("VV phone saved at exit, %d seconds left"),P.Prefs.Remaining);
			}
		}
	}

	void SaveLineOnCleanup(UWorld* World,bool,bool)
	{
		SaveLineAtExit(World);
	}

	void TickService(AViceVersaPlayerCharacter* Player, float Delta)
	{
		FPaperPhone* State = RetailSessions().Find(Player);
		if (!State || !Player->IsLocallyControlled()) return;
		FPaperPhone& P=*State;
		FPhonePrefs& S=P.Prefs;
		P.PlayWorld=Player->GetWorld()->GetUniqueID();
		const auto* Clock=P.Clock.Get();
		if (Clock && Clock->bAnimate && Clock->CycleSeconds>1.f && S.Remaining>0 && S.bSim)
		{
			const int32 Before=S.Remaining;
			P.ServiceFraction+=double(Delta)*SecondsPerDay/Clock->CycleSeconds;
			const int32 Seconds=FMath::FloorToInt(P.ServiceFraction);
			P.ServiceFraction-=Seconds;
			S.Remaining=FMath::Max(0,Before-Seconds);
			const int32 Unit = S.Remaining<SecondsPerDay ? 60 : 3600;
			if (P.Page==EPhonePage::Wallet && Before/Unit!=S.Remaining/Unit) P.bRefresh=true;
			if (S.Remaining==0)
			{
				P.bRefresh=true;
				WritePhone(P);
				PlayCue(P,TEXT("Text"),true);
			}
		}
		// Back up elapsed play time while driving or while the handset is hidden.
		P.Autosave+=Delta;
		if (P.Autosave>=30.f)
		{
			P.Autosave=0;
			WritePhone(P);
		}
		if (!S.bWelcomed) P.IntroDelay-=Delta;
		if (const TCHAR* Why=P.Blocked())
		{
			if (P.Line!=ECallState::Idle)
			{
				EndLine(P,true);
				P.Notice=Why;
			}
			return;
		}
		if (!S.bWelcomed && (P.IntroDelay<=0 || P.bRaised))
		{
			S.bWelcomed=true;
			if (!S.bRepaid)
			{
				AddText(P,S.MikeMessages,TEXT("Mike"),TEXT("Yo, I paid your SIM for 30 days. You owe me $40. Pay me in Wallet."));
				S.bMikeUnread=!(P.Page==EPhonePage::Thread && P.Peer==0);
				P.bRefresh=true;
				PlayCue(P,TEXT("Text"),true);
			}
			WritePhone(P);
		}
		if (P.Line==ECallState::Idle && S.bCallback && (P.CallbackDelay-=Delta)<=0)
		{
			P.CallbackDelay=3.f;
			P.Line=ECallState::Ringing;
			P.CallTime=0;
			P.ChimeIn=0;
			P.bRefresh=true;
		}
		if (P.Line==ECallState::Idle) return;
		const int32 Whole=FMath::FloorToInt(P.CallTime);
		P.CallTime+=Delta;
		if (P.Line==ECallState::Dialing && P.CallTime>=1.35f) ConnectLine(P,false);
		else if (P.Line==ECallState::Connected && Whole!=FMath::FloorToInt(P.CallTime)) P.bRefresh=true;
		else if (P.Line==ECallState::Ringing)
		{
			if (!S.bQuiet && P.bRaised && P.Page!=EPhonePage::Lock && P.Page!=EPhonePage::Keypad && P.Page!=EPhonePage::Ring && P.Page!=EPhonePage::PayMike && P.Page!=EPhonePage::Renew && P.Page!=EPhonePage::Purchase)
			{
				P.Peer=0;
				P.Open(EPhonePage::Ring);
			}
			P.ChimeIn-=Delta;
			if (P.ChimeIn<=0.f) { PlayCue(P,TEXT("Ring"),true); P.ChimeIn=1.65f; }
			if (P.CallTime>=20.f) EndLine(P,true);
		}
	}

	bool ReadPrints(FPaperPhone& Phone)
	{
		Phone.Prints.Reset();
		for (const TCHAR* Key : {TEXT("Palms"), TEXT("Marina"), TEXT("Marsh"), TEXT("Flamingo")})
		{
			const FString Path = FString::Printf(TEXT("/Game/ViceVersa/Phone/DA_Wall_%s.DA_Wall_%s"), Key, Key);
			UObject* Data = LoadObject<UObject>(nullptr, *Path);
			if (!Data) return false;
			const auto* Title = FindFProperty<FStrProperty>(Data->GetClass(), TEXT("Title"));
			const auto* Art = FindFProperty<FObjectPropertyBase>(Data->GetClass(), TEXT("Art"));
			const auto* Price = FindFProperty<FIntProperty>(Data->GetClass(), TEXT("PriceUSD"));
			const auto* MB = FindFProperty<FIntProperty>(Data->GetClass(), TEXT("StorageMB"));
			const auto* Material = Art ? Cast<UMaterialInterface>(Art->GetObjectPropertyValue_InContainer(Data)) : nullptr;
			if (!Title || !Material || !Price || !MB) return false;
			Phone.Prints.Add(FPhonePrint{Key, Title->GetPropertyValue_InContainer(Data), Material->GetPathName(),
				FMath::Max(0, Price->GetPropertyValue_InContainer(Data)), FMath::Max(0, MB->GetPropertyValue_InContainer(Data))});
		}
		return true;
	}

	void PhoneCursor(APlayerController* PC, bool bShow)
	{
		if (bShow)
		{
			FInputModeGameAndUI Mode;
			Mode.SetHideCursorDuringCapture(false);
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			PC->SetInputMode(Mode);
		}
		else
		{
			PC->SetInputMode(FInputModeGameOnly());
		}
		PC->SetShowMouseCursor(bShow);
	}

	FLinearColor Dye(uint32 RGB)
	{
		return FLinearColor::FromSRGBColor(FColor(uint8(RGB >> 16), uint8(RGB >> 8), uint8(RGB)));
	}

	// Each painted control supplies its own hit rectangle. Navigation uses their drawing order.
	struct FPaperScreen
	{
		FPaperPhone& P;
		UUserWidget* Face;
		int32 Sheets = 0;
		int32 Lines = 0;
		static constexpr uint32 Navy = 0x203149, Blue = 0x324965, Mint = 0x70E1C5, Gold = 0xFFCA4E, White = 0xFFF6DA;

		UWidget* Layer(const TCHAR* Type, int32 Number)
		{
			return Face->GetWidgetFromName(*FString::Printf(TEXT("%s%d"), Type, Number));
		}

		void Place(UWidget* Part, float X, float Y, float W, float H, int32 Z)
		{
			UCanvasPanelSlot* Slot = CastChecked<UCanvasPanelSlot>(Part->Slot);
			Slot->SetPosition(FVector2D(X,Y));
			Slot->SetSize(FVector2D(W,H));
			Slot->SetZOrder(Z);
			Part->SetVisibility(ESlateVisibility::HitTestInvisible);
		}

		void Box(float X, float Y, float W, float H, uint32 Color)
		{
			if (!ensure(Sheets < 41)) return;
			UImage* Image = CastChecked<UImage>(Layer(TEXT("Sheet"), Sheets++));
			Place(Image,X,Y,W,H,Sheets);
			Image->SetColorAndOpacity(Dye(Color));
		}

		void Label(const FString& Value, float X, float Y, float W, float Size, uint32 Color = White,
			ETextJustify::Type Align = ETextJustify::Center)
		{
			if (!ensure(Lines < 48)) return;
			UTextBlock* Line = CastChecked<UTextBlock>(Layer(TEXT("Ink"), Lines++));
			const float Scale = Size / 48.f;
			Place(Line,X,Y,W/Scale,92,50+Lines);
			Line->SetRenderScale(FVector2D(Scale, Scale));
			Line->SetColorAndOpacity(FSlateColor(Dye(Color)));
			Line->SetJustification(Align);
			Line->SetText(FText::FromString(Value));
		}

		bool Target(int32 X, int32 Y, int32 W, int32 H)
		{
			return P.Targets.Add(FPhoneTarget{FVector2D(X,Y),FVector2D(W,H)}) == P.Focus;
		}

		void Button(const FString& Name, int32 X, int32 Y, int32 W, int32 H, float Size = 33)
		{
			const bool bHot = Target(X,Y,W,H);
			Box(X,Y,W,H,bHot ? Gold : Blue);
			Label(Name,X,Y+(H-Size*1.59f)*.5f,W,Size,bHot ? Navy : White);
		}

		void App(int32 Index, const TCHAR* Art, const TCHAR* Name, bool bDot=false)
		{
			const int32 X=8+Index%3*196, Y=497+Index/3*208;
			const bool bHot=Target(X,Y,192,198);
			if (bHot) Box(X+24,Y,144,144,Gold);
			UImage* Icon=CastChecked<UImage>(Layer(TEXT("Sheet"),41+Index));
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Phone/M_Icon_%s.M_Icon_%s"),Art,Art);
			Icon->SetBrushFromMaterial(LoadObject<UMaterialInterface>(nullptr,*Path));
			Place(Icon,X+32,Y+8,128,128,35);
			Label(Name,X-3,Y+149,198,Index==5 ? 22 : 26,bHot ? Gold : White);
			if (bDot)
			{
				UImage* Dot=CastChecked<UImage>(Layer(TEXT("Sheet"),Sheets++));
				Place(Dot,X+131,Y+2,40,40,38);
				Dot->SetColorAndOpacity(Dye(0xFF5527));
				Label(TEXT("!"),X+131,Y-1,40,25);
			}
		}

		void Home()
		{
			Box(0,469,600,611,Navy);
			const auto& S=P.Prefs;
			App(0,TEXT("Calls"),TEXT("Calls"),S.bMissed || P.Line==ECallState::Ringing);
			App(1,TEXT("Texts"),TEXT("Texts"),S.bMikeUnread || S.bCarrierUnread);
			App(2,TEXT("Wallet"),TEXT("Wallet"),S.bSim && !S.Remaining);
			App(3,TEXT("People"),TEXT("Contacts"));
			App(4,TEXT("Gear"),TEXT("Settings"));
			App(5,TEXT("Prints"),TEXT("Wallpapers"));
			Button(TEXT("Lock"),22,939,267,114,31);
			Button(TEXT("Put away"),311,939,267,114,31);
		}

		void Alert()
		{
			const auto& S=P.Prefs;
			FString Note;
			if (P.Line==ECallState::Ringing) Note=TEXT("Mike calling");
			else if (S.bSim && S.Remaining==0) Note=TEXT("Bill due in Wallet");
			else if (S.bMissed) Note=TEXT("Missed call   /   Mike");
			else if (S.bMikeUnread) Note=TEXT("Mike   /   New text");
			else if (S.bCarrierUnread) Note=TEXT("VV Mobile   /   New text");
			if (!Note.IsEmpty() && !S.bQuiet)
			{
				Box(24,716,552,105,Navy);
				Box(24,716,12,105,Mint);
				Label(Note,40,740,524,33);
			}
		}

		void Paragraph(FString Value, int32 X, int32 Y, int32 W, int32 Limit, int32 MaxLines=4, int32 Size=26)
		{
			for (int32 I=0; I<MaxLines && !Value.IsEmpty(); ++I)
			{
				int32 N=FMath::Min(Limit,Value.Len());
				if (N<Value.Len() && Value[N]!=' ')
				{
					int32 Gap;
					if (Value.Left(N).FindLastChar(' ',Gap) && Gap>Limit/2) N=Gap;
				}
				FString Row=Value.Left(N);
				Value.RightChopInline(N);
				Value.TrimStartInline();
				if (I==MaxLines-1 && !Value.IsEmpty()) Row=Row.Left(Limit-2)+TEXT("...");
				Label(Row,X,Y+I*(Size*1.55f),W,Size,White,ETextJustify::Left);
			}
		}

		void StoreMap()
		{
			Heading(TEXT("Store map"));
			UImage* Chart=CastChecked<UImage>(Layer(TEXT("Sheet"),41));
			Chart->SetBrushFromTexture(LoadObject<UTexture2D>(nullptr,TEXT("/Game/ViceVersa/Phone/Retail/T_VVRetail.T_VVRetail")));
			Place(Chart,25,160,550,590,2);
			// The island inset uses metres. The mainland uses the rotated terrain grid.
			auto Project=[](FVector World)
			{
				const double X=World.X*.01, Y=World.Y*.01;
				if (X>=-1220 && X<430 && Y>=-170 && Y<349)
					return FVector2D(25+(X+1220)/3,577+(Y+170)/3);
				return FVector2D(25+(341+(X+Y+7.025)/32.8)*.9,160+(477+(Y-X+20.975)/32.8)*.9);
			};
			Box(25,160,172,43,Navy);
			Label(TEXT("Mainland"),25,160,172,25);
			Box(25,577,175,43,Navy);
			Label(TEXT("Key Lento"),25,577,175,25);
			for (int32 I=0; I<P.Stores.Num(); ++I)
			{
				const FVVOutlet& S=P.Stores[I];
				const FVector2D At=Project(S.Center);
				const int32 X=FMath::RoundToInt(At.X), Y=FMath::RoundToInt(At.Y);
				const bool bHot=Target(X-34,Y-56,68,71);
				if (bHot) P.Pin=I;
				const uint32 Ink=bHot ? Gold : S.bSimOnly ? 0xFF8953 : Mint;
				Box(X-4,Y-15,8,16,Navy);
				Box(X-24,Y-54,48,47,Navy);
				Box(X-20,Y-50,40,39,Ink);
				Label(FString::FromInt(I+1),X-20,Y-52,40,26,Navy);
			}
			const FVector2D Here=Project(P.MapPosition);
			if (Here.X>=33 && Here.X<567 && Here.Y>=168 && Here.Y<742)
			{
				Box(Here.X-10,Here.Y-10,20,20,White);
				Box(Here.X-6,Here.Y-6,12,12,0xDE303D);
			}
			const FVVOutlet& S=P.Stores[P.Pin];
			const double Metres=FVector::Dist2D(P.MapPosition,S.Center)*.01;
			Label(FString::Printf(TEXT("%d   %s"),P.Pin+1,*S.Title),26,763,550,37,Gold,ETextJustify::Left);
			Label(S.bSimOnly ? TEXT("SIMs only") : TEXT("Phones + SIMs"),27,838,373,29,Mint,ETextJustify::Left);
			Label(Metres<1000 ? FString::Printf(TEXT("%.0f m"),Metres) : FString::Printf(TEXT("%.1f km"),Metres/1000),
				360,838,213,29,White,ETextJustify::Right);
			Button(TEXT("Wallet"),25,935,550,111);
		}

		void Retail()
		{
			const FVVOutlet& Store=P.Stores[P.Site];
			const bool bDone=P.Page==EPhonePage::Receipt;
			if (P.Notice.IsEmpty()) Heading(P.Page==EPhonePage::Compare ? TEXT("Compare") :
				P.Page==EPhonePage::Desk ? TEXT("VV Mobile") : bDone ? TEXT("All set") : TEXT("Checkout"));
			Box(22,166,556,100,Mint);
			Label(Store.Title,40,191,350,30,Navy,ETextJustify::Left);
			Label(FString::Printf(TEXT("$%d"),P.Prefs.Cash),363,184,192,37,Navy,ETextJustify::Right);
			if (P.Page==EPhonePage::Desk)
			{
				Button(TEXT("Compare phones"),22,309,556,143,36);
				Button(FString::Printf(TEXT("%s SIM    $%d"),P.Prefs.bSim ? TEXT("Replace") : TEXT("Install"),P.SimUSD),22,481,556,143);
				Button(FString::Printf(TEXT("Add %d days    $%d"),P.TermDays,P.Rate),22,653,556,143);
				Label(P.Coverage(),22,820,556,28,Mint);
				Button(TEXT("Leave counter"),22,924,556,116);
				return;
			}
			if (P.Page==EPhonePage::Compare)
			{
				for (int32 I=0; I<P.Handsets.Num(); ++I)
				{
					const auto& H=P.Handsets[I];
					const int32 Y=291+I*207;
					const bool bHot=Target(22,Y,556,189);
					const uint32 Color=bHot ? Navy : White;
					Box(22,Y,556,189,bHot ? Gold : Blue);
					Box(22,Y,10,189,I==0 ? Mint : I==1 ? 0xFF8453 : 0xA09BFF);
					Label(H.Name,48,Y+7,309,36,Color,ETextJustify::Left);
					const FString Price=P.Model==H.Key ? TEXT("In use") : P.OwnsModel(I) ? TEXT("Owned") : FString::Printf(TEXT("$%d"),H.Price);
					Label(Price,325,Y+10,231,32,bHot ? Navy : Mint,ETextJustify::Right);
					Label(FString::Printf(TEXT("%d GB   %s camera"),H.GB,*H.Camera),48,Y+74,511,28,Color,ETextJustify::Left);
					Label(FString::Printf(TEXT("%d ms launch%s"),H.LaunchMS,H.bVideo ? TEXT("   + Video") : TEXT("")),48,Y+127,514,25,Color,ETextJustify::Left);
				}
				Button(TEXT("Back"),22,927,556,113);
				return;
			}
			const bool bSim=P.Offer==SimOffer, bPlan=P.Offer==PlanOffer;
			const FString Title=bSim ? (bDone ? TEXT("SIM installed") : P.Prefs.bSim ? TEXT("Replace SIM") : TEXT("Install SIM")) :
				bPlan ? FString::Printf(TEXT("%d days"),P.TermDays) : P.Handsets[P.Offer].Name;
			Label(Title,18,321,564,48);
			if (bPlan || bSim)
			{
				Label(Store.bSimOnly ? TEXT("SIMs only") : TEXT("VV Mobile"),20,436,560,33,Gold);
				Label(bDone ? P.Coverage() : bSim ? TEXT("Keeps your plan") : TEXT("Keeps unused days"),20,532,560,30,Mint);
			}
			else
			{
				const auto& H=P.Handsets[P.Offer];
				Label(FString::Printf(TEXT("%d GB   %s camera"),H.GB,*H.Camera),18,435,564,30,Gold);
				Label(bDone ? TEXT("Your data is here") : TEXT("Transfers all data"),18,532,564,31,Mint);
			}
			if (bDone)
			{
				Button(TEXT("Done"),22,728,556,134,38);
				if (!Store.bSimOnly) Button(TEXT("Back to store"),22,915,556,125);
			}
			else
			{
				const int32 Cost=P.Price();
				Label(P.Prefs.Cash<Cost ? FString::Printf(TEXT("Need $%d more"),Cost-P.Prefs.Cash)
					: FString::Printf(TEXT("$%d after purchase"),P.Prefs.Cash-Cost),22,650,556,31,Gold);
				Button(TEXT("Cancel"),22,787,250,161);
				Button(Cost ? FString::Printf(TEXT("Pay $%d"),Cost) : TEXT("Equip"),290,787,288,161);
			}
		}

		void Account()
		{
			const FPhonePrefs& S=P.Prefs;
			if (P.Notice.IsEmpty()) Heading(TEXT("Wallet"));
			Box(22,175,556,156,Mint);
			Label(TEXT("Balance"),39,226,240,31,Navy,ETextJustify::Left);
			Label(FString::Printf(TEXT("$%d"),S.Cash),208,193,340,65,Navy,ETextJustify::Right);
			Label(TEXT("VV Mobile"),24,362,552,34,White,ETextJustify::Left);
			Label(P.Coverage(),210,370,364,28,S.Remaining ? Mint : Gold,ETextJustify::Right);
			Label(FString::Printf(TEXT("$%d every %d days"),P.Rate,P.TermDays),24,430,552,28,Mint,ETextJustify::Left);
			Button(!S.bSim ? TEXT("No SIM") : S.Remaining==0 ? TEXT("Pay bill") : TEXT("Plan active"),22,502,556,105);
			Label(TEXT("Mike's advance"),25,660,550,33,White,ETextJustify::Left);
			Label(S.bRepaid ? TEXT("Paid") : TEXT("$40"),379,656,193,37,Mint,ETextJustify::Right);
			Button(S.bRepaid ? TEXT("Paid Mike") : TEXT("Pay Mike"),22,744,556,111);
			Button(TEXT("Stores"),22,942,272,107);
			Button(TEXT("Home"),306,942,272,107);
		}

		void ConfirmPayment(bool bMike)
		{
			const int32 Price=bMike ? MikeDebt : P.Rate;
			Heading(TEXT("Wallet"));
			Label(bMike ? TEXT("Pay Mike?") : TEXT("Renew SIM?"),18,223,564,48);
			Label(FString::Printf(TEXT("$%d"),Price),10,348,580,79,Mint);
			const FString Hint=bMike ? TEXT("Repay his advance") : FString::Printf(TEXT("%d days of service"),P.TermDays);
			Label(Hint,15,556,570,31);
			Label(FString::Printf(TEXT("$%d left"),P.Prefs.Cash-Price),20,646,560,34,Gold);
			Button(TEXT("Cancel"),20,863,269,149);
			Button(TEXT("Pay"),310,863,269,149);
		}

		void Directory()
		{
			const bool bInbox=P.Page==EPhonePage::Inbox;
			const bool bCalls=P.Page==EPhonePage::Calls;
			Heading(bInbox ? TEXT("Texts") : bCalls ? TEXT("Calls") : TEXT("Contacts"));
			if (P.Blocked()) Label(P.Blocked(),12,181,576,29,Gold);
			for (int32 I=0; I<2; I++)
			{
				const int32 Y=275+I*207;
				const bool bHot=Target(20,Y,560,178);
				Box(20,Y,560,178,bHot ? Gold : Blue);
				Label(ContactName(I),48,Y+17,500,40,bHot ? Navy : White,ETextJustify::Left);
				FString Sub=ContactNumber(I);
				if (bInbox)
				{
					const bool bUnread=I ? P.Prefs.bCarrierUnread : P.Prefs.bMikeUnread;
					const bool bAny=!(I ? P.Prefs.CarrierMessages : P.Prefs.MikeMessages).IsEmpty();
					Sub=bUnread ? TEXT("New message") : bAny ? TEXT("View messages") : TEXT("Start a text");
				}
				if (bCalls && I==0 && P.Line==ECallState::Ringing) Sub=TEXT("Incoming call");
				Label(Sub,48,Y+98,520,29,bHot ? Navy : Mint,ETextJustify::Left);
				Label(TEXT(">"),450,Y+50,111,40,bHot ? Navy : White);
			}
			if (bCalls) Button(P.Prefs.bMissed ? TEXT("Recent   /   Missed call") : TEXT("Recent calls"),20,708,560,129,30);
			Button(TEXT("Home"),20,935,560,117);
		}

		void Person()
		{
			Heading(TEXT("Contact"));
			Label(ContactName(P.Peer),12,249,576,58);
			Label(ContactNumber(P.Peer),12,381,576,36,Mint);
			Button(TEXT("Call"),22,541,556,128);
			Button(TEXT("Text"),22,708,556,128);
			Button(TEXT("Back"),22,930,556,121);
		}

		void History(bool bCalls)
		{
			if (P.Notice.IsEmpty()) Heading(bCalls ? TEXT("Recent calls") : ContactName(P.Peer));
			TArray<FString> Entries;
			(bCalls ? P.Prefs.CallRecords : P.History(P.Prefs)).ParseIntoArrayLines(Entries,true);
			const int32 Count=bCalls ? 4 : 2;
			const int32 Last=Entries.Num()-P.Offset;
			if (Entries.IsEmpty()) Label(bCalls ? TEXT("No calls yet") : TEXT("No messages yet"),10,378,580,33,Mint);
			for (int32 I=FMath::Max(0,Last-Count), J=0; I<Last; ++I,++J)
			{
				FString Meta,Text;
				if (!Entries[I].Split(TEXT("|"),&Meta,&Text)) continue;
				const int32 Y=167+J*(bCalls ? 163 : 260);
				const bool bMine=Meta.StartsWith(TEXT("You "));
				const int32 X=bMine ? 48 : 15;
				Box(X,Y,534,bCalls ? 148 : 247,Blue);
				Box(X,Y,9,bCalls ? 148 : 247,bMine ? Gold : Mint);
				Label(Meta,X+23,Y+8,502,25,bMine ? Gold : Mint,ETextJustify::Left);
				Paragraph(Text,X+23,Y+57,504,22,4,bCalls ? 32 : 25);
			}
			if (bCalls)
			{
				Button(TEXT("Older"),17,838,271,102,29);
				Button(TEXT("Newer"),309,838,271,102,29);
			}
			else
			{
				Button(TEXT("Write"),17,695,272,107,32);
				Button(P.Peer==0 ? TEXT("Call me") : TEXT("Call"),309,695,271,107,32);
				Button(TEXT("Older"),17,818,272,99,29);
				Button(TEXT("Newer"),309,818,271,99,29);
			}
			Button(TEXT("Back"),17,955,563,101,30);
		}

		void Keyboard()
		{
			if (P.Notice.IsEmpty()) Heading(FString(TEXT("To  "))+ContactName(P.Peer));
			Box(14,163,572,213,Blue);
			Paragraph(P.Draft(P.Prefs)+TEXT("_"),28,181,544,23,4,25);
			const TCHAR* Keys=P.bSymbols ? SymbolKeys : LetterKeys;
			for (int32 I=0; I<30; ++I)
			{
				FString Name;
				if (I<26) Name=FString::Chr(Keys[I]);
				else if (I==26) Name=P.bSymbols ? TEXT("ABC") : TEXT("123");
				else if (I==27) Name=TEXT("Spc");
				else if (I==28) Name=TEXT(".");
				else Name=TEXT("<");
				Button(Name,10+I%6*98,389+I/6*107,90,98,Name.Len()==1 ? 34 : 24);
			}
			Button(TEXT("Send"),10,941,282,117);
			Button(TEXT("Back"),305,941,283,117);
		}

		void Voice()
		{
			const bool bRing=P.Page==EPhonePage::Ring;
			const bool bLive=P.Line==ECallState::Connected;
			Heading(bRing ? TEXT("Incoming") : bLive ? TEXT("On call") : TEXT("Dialing"));
			Label(ContactName(P.Peer),15,180,570,50);
			const int32 Seconds=int32(P.CallTime);
			Label(bLive ? FString::Printf(TEXT("%02d:%02d"),Seconds/60,Seconds%60) : FString(ContactNumber(P.Peer)),12,280,576,34,Mint);
			if (bRing)
			{
				Button(TEXT("Answer"),25,569,550,151);
				Button(TEXT("Decline"),25,805,550,151);
				return;
			}
			Box(20,376,560,234,Blue);
			Paragraph(P.Caption,41,402,516,22,4,27);
			if (bLive)
			{
				Button(TEXT("Ask about plan"),20,636,560,109,31);
				Button(P.Peer==0 ? TEXT("Ask about $40") : TEXT("Ask about bill"),20,757,560,109,31);
			}
			Button(TEXT("Hang up"),20,915,560,131,35);
		}

		void Heading(const FString& Name)
		{
			Label(Name,34,73,536,47,Gold,ETextJustify::Left);
		}

		void Settings()
		{
			const FPhonePrefs& S = P.Prefs;
			Heading(TEXT("Settings"));
			const TCHAR* Names[] = { TEXT("Brightness"), TEXT("Volume"), TEXT("Ringtone"), TEXT("Airplane mode"),
				TEXT("Do Not Disturb"), TEXT("Wallpaper"), TEXT("Storage"), TEXT("Passcode") };
			const FString Values[] = {
				FString::Printf(TEXT("-   %d%%   +"),S.Light), FString::Printf(TEXT("-   %d%%   +"),S.Volume),
				FString(ToneNames[S.Tone]) + TEXT("  >"), S.bFlight ? TEXT("ON") : TEXT("OFF"),
				S.bQuiet ? TEXT("ON") : TEXT("OFF"), TEXT("Shop  >"), FString::Printf(TEXT("%d GB  >"),P.CapacityGB),
				S.Digest.IsEmpty() ? TEXT("Set  >") : TEXT("On  >") };
			for (int32 I=0; I<8; ++I)
			{
				const int32 Y = 169+I*98;
				const bool bHot = Target(20,Y,560,90);
				Box(20,Y,560,90,bHot ? Gold : Blue);
				Label(Names[I],38,Y+19,350,31,bHot ? Navy : White,ETextJustify::Left);
				Label(Values[I],300,Y+21,259,29,bHot ? Navy : Mint,ETextJustify::Right);
			}
			Button(TEXT("Home"),20,974,560,88);
		}

		void Shop()
		{
			const FPhonePrint& Item = P.Prints[P.Pick];
			const bool bOwned = P.Owns(Item);
			Box(0,62,600,102,Navy);
			Label(TEXT("Wallpapers"),24,83,342,35,White,ETextJustify::Left);
			Label(FString::Printf(TEXT("$%d"),P.Prefs.Cash),399,85,175,33,Mint,ETextJustify::Right);
			Label(FString::Printf(TEXT("%d / %d"),P.Pick+1,P.Prints.Num()),318,92,130,26,Gold,ETextJustify::Center);
			Box(0,674,600,410,Navy);
			Button(TEXT("<"),18,694,91,101,43);
			Button(TEXT(">"),491,694,91,101,43);
			Label(Item.Title,107,684,386,37);
			const FString Price = bOwned ? FString(TEXT("Owned")) : FString::Printf(TEXT("$%d"),Item.Price);
			Label(FString::Printf(TEXT("%s   /   %d MB"),*Price,Item.MB),108,748,384,27,Mint);
			if (!bOwned)
			{
				Button(FString::Printf(TEXT("Buy for $%d"),Item.Price),18,823,564,108,38);
			}
			else
			{
				Button(P.Prefs.Lock == Item.Key ? TEXT("Lock  ON") : TEXT("Set lock"),18,823,273,108,30);
				Button(P.Prefs.Home == Item.Key ? TEXT("Home  ON") : TEXT("Set home"),309,823,273,108,30);
			}
			Button(TEXT("Back"),18,953,564,101);
		}

		void Purchase()
		{
			const FPhonePrint& Item = P.Prints[P.Pick];
			Box(0,544,600,536,Navy);
			Label(Item.Title,20,578,560,49,Gold);
			Label(FString::Printf(TEXT("Buy for $%d?"),Item.Price),18,685,564,40);
			Label(FString::Printf(TEXT("$%d left    /    %d MB"),P.Prefs.Cash-Item.Price,Item.MB),18,797,564,31,Mint);
			Button(TEXT("Cancel"),18,925,272,121);
			Button(TEXT("Buy"),310,925,272,121);
		}

		void Storage()
		{
			Heading(TEXT("Storage"));
			const int64 Used = P.UsedMB();
			const int64 Total = int64(P.CapacityGB)*1000;
			Label(P.Model + FString::Printf(TEXT("   /   %d GB"),P.CapacityGB),32,222,536,38,White,ETextJustify::Left);
			Box(32,340,536,35,Blue);
			Box(32,340,FMath::Clamp(536.f*Used/Total,4.f,536.f),35,Mint);
			Label(FString::Printf(TEXT("%lld MB used"),(long long)Used),32,397,536,34,Mint,ETextJustify::Left);
			Label(FString::Printf(TEXT("%lld MB free"),(long long)FMath::Max<int64>(0,Total-Used)),32,477,536,34,White,ETextJustify::Left);
			Box(32,603,536,4,Blue);
			Label(TEXT("Apps"),32,660,536,34,White,ETextJustify::Left);
			Label(TEXT("32 MB"),32,660,536,34,Gold,ETextJustify::Right);
			Label(TEXT("Wallpapers"),32,764,536,34,White,ETextJustify::Left);
			Label(FString::Printf(TEXT("%lld MB"),(long long)(Used-32)),32,764,536,34,Gold,ETextJustify::Right);
			Button(TEXT("Settings"),20,946,560,107);
		}

		void Pad()
		{
			const TCHAR* Titles[] = {TEXT("Unlock"),TEXT("Current code"),TEXT("New passcode"),TEXT("Confirm code")};
			Label(Titles[int32(P.CodeStep)],20,116,560,44);
			for (int32 I=0; I<4; ++I) Box(153+I*81,256,51,40,I<P.Digits.Len() ? Gold : Blue);
			for (int32 I=0; I<12; ++I)
			{
				const FString Key = I==9 ? TEXT("Erase") : I==11 ? TEXT("Back") : FString::FromInt(I==10 ? 0 : I+1);
				Button(Key,25+I%3*186,389+I/3*165,174,148,I==9 || I==11 ? 32 : 49);
			}
		}

		void Paint(int32 Minute)
		{
			P.Targets.Reset();
			for (int32 I=0; I<48; ++I) Layer(TEXT("Sheet"),I)->SetVisibility(ESlateVisibility::Collapsed);
			for (int32 I=0; I<48; ++I) Layer(TEXT("Ink"),I)->SetVisibility(ESlateVisibility::Collapsed);
			const FPhonePrefs& S = P.Prefs;
			UImage* Wall = CastChecked<UImage>(Face->GetWidgetFromName(TEXT("Print")));
			const bool bLock = P.Page==EPhonePage::Lock;
			const bool bHome = P.Page==EPhonePage::Home;
			const bool bShop = P.Page==EPhonePage::Shop || P.Page==EPhonePage::Purchase;
			if (bLock || bHome || bShop)
			{
				const auto& Paper = P.Prints[bShop ? P.Pick : P.Lookup(bLock ? S.Lock : S.Home)];
				// Keep the focal point in the clear portion of each page without distorting the art.
				const float Offset = bLock ? 0.f : bHome ? -266.f : P.Page==EPhonePage::Purchase ? -235.f : -138.f;
				Place(Wall,0,Offset,600,1080,0);
				Wall->SetBrushFromMaterial(LoadObject<UMaterialInterface>(nullptr,*Paper.Art));
			}
			else Box(0,0,600,1080,Navy);
			const FString Time = FString::Printf(TEXT("%02d:%02d"),Minute/60,Minute%60);
			Box(0,0,600,66,Navy);
			Label(bLock ? FString(TEXT("VV")) : Time,29,10,220,29,White,ETextJustify::Left);
			FString Status = !S.bSim ? TEXT("NO SIM") : S.bFlight ? TEXT("AIR") : S.Remaining<=0 ? TEXT("DUE") : TEXT("VV 4G");
			if (S.bQuiet) Status+=TEXT("   DND");
			Label(Status,215,15,355,25,Mint,ETextJustify::Right);
			switch (P.Page)
			{
				case EPhonePage::Lock:
					Label(Time,0,95,600,105,S.Lock==TEXT("Marina") ? White : Navy);
					Alert();
					Box(0,842,600,238,Navy);
					Button(TEXT("Unlock"),28,866,544,114,42);
					Button(TEXT("Put away"),28,989,544,76,27);
					break;
				case EPhonePage::Home: Home(); break;
				case EPhonePage::Wallet: Account(); break;
				case EPhonePage::Outlets: StoreMap(); break;
				case EPhonePage::Desk:
				case EPhonePage::Compare:
				case EPhonePage::Checkout:
				case EPhonePage::Receipt: Retail(); break;
				case EPhonePage::PayMike: ConfirmPayment(true); break;
				case EPhonePage::Renew: ConfirmPayment(false); break;
				case EPhonePage::Calls:
				case EPhonePage::Inbox:
				case EPhonePage::Directory: Directory(); break;
				case EPhonePage::Person: Person(); break;
				case EPhonePage::Thread: History(false); break;
				case EPhonePage::Recent: History(true); break;
				case EPhonePage::Compose: Keyboard(); break;
				case EPhonePage::Voice:
				case EPhonePage::Ring: Voice(); break;
				case EPhonePage::Settings: Settings(); break;
				case EPhonePage::Shop: Shop(); break;
				case EPhonePage::Purchase: Purchase(); break;
				case EPhonePage::Storage: Storage(); break;
				case EPhonePage::Keypad: Pad(); break;
				case EPhonePage::CodeOptions:
					Heading(TEXT("Passcode"));
					Label(TEXT("Passcode is on"),25,321,550,41);
					Button(TEXT("Change code"),25,518,550,127);
					Button(TEXT("Turn off"),25,678,550,127);
					Button(TEXT("Back"),25,925,550,114);
					break;
			}
			if (!P.Notice.IsEmpty() && !((P.Page==EPhonePage::Calls || P.Page==EPhonePage::Inbox || P.Page==EPhonePage::Directory) && P.Blocked()))
			{
				const bool bHeader = P.Page==EPhonePage::Compose || P.Page==EPhonePage::Thread
					|| P.Page==EPhonePage::Recent || P.Page==EPhonePage::Wallet || P.Shopping();
				const int32 Y = bHeader ? 76 : P.Page==EPhonePage::Keypad ? 306 : 208;
				Box(15,Y,570,72,Gold);
				Label(P.Notice,15,Y+10,570,31,Navy);
			}
			if (S.Light<100)
			{
				UImage* Dim = CastChecked<UImage>(Layer(TEXT("Sheet"),47));
				Place(Dim,0,0,600,1080,98);
				Dim->SetColorAndOpacity(FLinearColor(0,0,0,(100-S.Light)*.009f));
			}
			P.Display->RequestRenderUpdate();
			P.DisplayMinute = Minute;
			P.bRefresh = false;
		}
	};

	bool BuildPhone(AViceVersaPlayerCharacter* Player, FPaperPhone& Phone, APlayerController* PC)
	{
		if (Phone.Rig.IsValid() && Phone.Display.IsValid())
		{
			return true;
		}
		const FHandsetOffer* Spec=Phone.Equipped();
		UClass* ScreenClass = LoadClass<UUserWidget>(nullptr, TEXT("/Game/ViceVersa/Phone/WBP_Handset.WBP_Handset_C"));
		UStaticMesh* Grip = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ViceVersa/Phone/SM_PaperGrip.SM_PaperGrip"));
		UStaticMesh* Touch = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ViceVersa/Phone/SM_PaperTouch.SM_PaperTouch"));
		UCameraComponent* Camera = Player->FindComponentByClass<UCameraComponent>();
		if (!ensure(Spec && ScreenClass && Grip && Touch && Camera))
		{
			return false;
		}
		UStaticMesh* Shell=LoadObject<UStaticMesh>(nullptr,*Spec->CasePath);
		if (!ensure(Shell && ReadPrints(Phone)))
		{
			return false;
		}

		UUserWidget* Face = CreateWidget<UUserWidget>(PC, ScreenClass);
		if (!ensure(Face))
		{
			return false;
		}
		Phone.CapacityGB = Spec->GB;
		for (const TCHAR* Name : { TEXT("Mark"), TEXT("TimeLabel"), TEXT("ModelLabel"), TEXT("CapacityLabel"), TEXT("PutAwayLabel"), TEXT("ActionHighlight") })
		{
			if (UWidget* Label = Face->GetWidgetFromName(Name)) Label->SetVisibility(ESlateVisibility::Collapsed);
		}
		if (!ensure(Face->GetWidgetFromName(TEXT("Sheet47")) && Face->GetWidgetFromName(TEXT("Ink47")))) return false;

		USceneComponent* Rig = NewObject<USceneComponent>(Player, TEXT("PaperPhoneRig"));
		Rig->SetupAttachment(Camera);
		Rig->RegisterComponent();
		Phone.Rig = Rig;
		auto AddCutout = [Rig, Player](FName Part, UStaticMesh* Mesh)
		{
			UStaticMeshComponent* Card = NewObject<UStaticMeshComponent>(Player, Part);
			Card->SetupAttachment(Rig);
			Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Card->SetCanEverAffectNavigation(false);
			Card->SetCastShadow(false);
			Card->SetOnlyOwnerSee(true);
			Card->SetStaticMesh(Mesh);
			Card->RegisterComponent();
			return Card;
		};
		AddCutout(TEXT("PhoneGrip"), Grip);
		Phone.Shell = AddCutout(TEXT("PhoneCase"), Shell);
		Phone.Finger = AddCutout(TEXT("PhoneTouch"), Touch);

		UWidgetComponent* Display = NewObject<UWidgetComponent>(Player, TEXT("PhoneDisplay"));
		Display->SetupAttachment(Rig);
		Display->SetWidgetSpace(EWidgetSpace::World);
		Display->SetBlendMode(EWidgetBlendMode::Opaque);
		Display->SetDrawSize(FVector2D(600, 1080));
		Display->SetWindowFocusable(false);
		Display->SetPivot(FVector2D(.5f, .5f));
		Display->SetManuallyRedraw(true);
		Display->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Display->SetCanEverAffectNavigation(false);
		Display->SetOnlyOwnerSee(true);
		Display->SetCastShadow(false);
		Display->SetRelativeLocationAndRotation(FVector(-.12, 0, .10), FRotator(0, 180, 0));
		const double Width = Spec->Width();
		Display->SetRelativeScale3D(FVector(Width / 600.0));
		Display->RegisterComponent();
		Display->SetWidget(Face);
		Display->RequestRenderUpdate();
		Phone.Display = Display;
		for (TActorIterator<AViceVersaDayNightCycle> It(Player->GetWorld()); It; ++It)
		{
			Phone.Clock = *It;
			break;
		}
		return true;
	}

	bool PhonePoint(APlayerController* PC, UWidgetComponent* Display, FVector2D& Local)
	{
		FVector Start, Direction;
		if (!PC || !Display || !PC->DeprojectMousePositionToWorld(Start, Direction))
		{
			return false;
		}
		const FVector Normal = Display->GetForwardVector();
		const double Dot = Direction.Dot(Normal);
		if (FMath::Abs(Dot) < .001)
		{
			return false;
		}
		const double Distance = (Display->GetComponentLocation() - Start).Dot(Normal) / Dot;
		Display->GetLocalHitLocation(Start + Distance * Direction, Local);
		return Distance >= 0;
	}

	void StowPhone(AViceVersaPlayerCharacter* Player, FPaperPhone& Phone)
	{
		if (Phone.Line!=ECallState::Idle) EndLine(Phone,true);
		if (Phone.bRaised)
		{
			Phone.bRaised = false;
			WritePhone(Phone);
		}
		if (Phone.bInView)
		{
			if (Phone.Preview.IsValid()) Phone.Preview->Stop();
			Phone.Rig->SetVisibility(false, true);
			USpringArmComponent* Arm = Player->FindComponentByClass<USpringArmComponent>();
			Arm->TargetArmLength = Phone.ArmLength;
			Arm->SocketOffset = Phone.SocketOffset;
			Arm->TargetOffset = Phone.TargetOffset;
			Arm->bDoCollisionTest = Phone.bArmCollision;
			Player->GetCharacterMovement()->MaxWalkSpeed = Phone.WalkSpeed;
			if (APlayerController* PC = Cast<APlayerController>(Player->GetController()))
			{
				PhoneCursor(PC, false);
			}
		}
		Phone.bAwaitUnlock=false;
		Phone.Open(EPhonePage::Lock);
		Phone.bInView = false;
		Phone.Lift = Phone.PressTime = 0.f;
	}

	void LowerPhone(FPaperPhone& P)
	{
		if (P.Line!=ECallState::Idle) EndLine(P);
		P.bAwaitUnlock=false;
		P.LaunchTime=0.f;
		P.bRaised = false;
		WritePhone(P);
	}

	void BackPhone(FPaperPhone& P)
	{
		switch (P.Page)
		{
			case EPhonePage::Settings: P.Open(EPhonePage::Home,4); break;
			case EPhonePage::Wallet: P.Open(EPhonePage::Home,2); break;
			case EPhonePage::Outlets: P.Open(EPhonePage::Wallet,2); break;
			case EPhonePage::Compare: P.Open(EPhonePage::Desk); break;
			case EPhonePage::Checkout:
				if (P.Stores[P.Site].bSimOnly) LowerPhone(P);
				else if (P.Offer<SimOffer) P.Open(EPhonePage::Compare,P.Offer);
				else P.Open(EPhonePage::Desk,P.Offer==SimOffer ? 1 : 2);
				break;
			case EPhonePage::PayMike: P.Open(EPhonePage::Wallet,1); break;
			case EPhonePage::Renew: P.Open(EPhonePage::Wallet); break;
			case EPhonePage::Directory: P.Open(EPhonePage::Home,3); break;
			case EPhonePage::Person: P.Open(EPhonePage::Directory,P.Peer); break;
			case EPhonePage::Inbox: P.Open(EPhonePage::Home,1); break;
			case EPhonePage::Thread: P.Open(EPhonePage::Inbox,P.Peer); break;
			case EPhonePage::Compose: WritePhone(P); VisitThread(P); break;
			case EPhonePage::Calls: P.Open(EPhonePage::Home); break;
			case EPhonePage::Recent: P.Open(EPhonePage::Calls,2); break;
			case EPhonePage::Voice:
			case EPhonePage::Ring: EndLine(P); break;
			case EPhonePage::Shop:
				if (P.bFromSettings) P.Open(EPhonePage::Settings,5);
				else P.Open(EPhonePage::Home,5);
				break;
			case EPhonePage::Purchase: P.Open(EPhonePage::Shop,2); break;
			case EPhonePage::Storage: P.Open(EPhonePage::Settings,6); break;
			case EPhonePage::Keypad:
				if (P.CodeStep == ECodeStep::Unlock) { P.bAwaitUnlock=false; P.Open(EPhonePage::Lock); }
				else P.Open(EPhonePage::Settings,7);
				break;
			case EPhonePage::CodeOptions: P.Open(EPhonePage::Settings,7); break;
			default: LowerPhone(P); break;
		}
	}

	void BrowsePrints(FPaperPhone& P, bool bSettings)
	{
		P.bFromSettings = bSettings;
		P.Pick = P.Lookup(bSettings ? P.Prefs.Lock : P.Prefs.Home);
		P.Open(EPhonePage::Shop,1);
	}

	void SetCodeStep(FPaperPhone& P, ECodeStep Next)
	{
		P.Open(EPhonePage::Keypad);
		P.CodeStep = Next;
	}

	void PressDigit(FPaperPhone& P, int32 Index)
	{
		if (Index==11) { BackPhone(P); return; }
		if (Index==9)
		{
			if (!P.Digits.IsEmpty()) P.Digits.LeftChopInline(1);
			return;
		}
		P.Digits += FString::FromInt(Index==10 ? 0 : Index+1);
		if (P.Digits.Len()<4) return;
		// This passcode is just a game mechanic. Never display or log the four digits.
		const FString Hash = FMD5::HashAnsiString(*(TEXT("VV-Phone-") + P.Digits));
		P.Digits.Reset();
		if (P.CodeStep==ECodeStep::Create)
		{
			SetCodeStep(P,ECodeStep::Repeat);
			P.FirstCode = Hash;
		}
		else if (P.CodeStep==ECodeStep::Repeat)
		{
			if (Hash!=P.FirstCode)
			{
				SetCodeStep(P,ECodeStep::Create);
				P.Notice = TEXT("Codes did not match");
				return;
			}
			FPhonePrefs S = P.Prefs;
			S.Digest = Hash;
			if (CommitPrefs(P,S)) P.Open(EPhonePage::Settings,7);
		}
		else if (Hash!=P.Prefs.Digest) P.Notice = TEXT("Incorrect code");
		else P.Open(P.CodeStep==ECodeStep::Unlock ? EPhonePage::Home : EPhonePage::CodeOptions);
	}

	void PhoneSetting(FPaperPhone& P, int32 Index, int32 Direction)
	{
		FPhonePrefs S = P.Prefs;
		switch (Index)
		{
			case 0: S.Light = FMath::Clamp(S.Light+10*Direction,20,100); break;
			case 1: S.Volume = FMath::Clamp(S.Volume+10*Direction,0,100); break;
			case 2: S.Tone = (S.Tone+Direction+3)%3; break;
			case 3: S.bFlight = !S.bFlight; break;
			case 4: S.bQuiet = !S.bQuiet; break;
			case 5: BrowsePrints(P,true); return;
			case 6: P.Open(EPhonePage::Storage); return;
			case 7: SetCodeStep(P,S.Digest.IsEmpty() ? ECodeStep::Create : ECodeStep::Verify); return;
			default: BackPhone(P); return;
		}
		if (CommitPrefs(P,S) && (Index==1 || Index==2))
		{
			if (P.Preview.IsValid()) P.Preview->Stop();
			if (S.Volume==0) return;
			const TCHAR* Name = ToneNames[S.Tone];
			const FString Path = FString::Printf(TEXT("/Game/ViceVersa/Phone/S_Ring_%s.S_Ring_%s"),Name,Name);
			if (USoundBase* Tone = LoadObject<USoundBase>(nullptr,*Path))
			{
				P.Preview = UGameplayStatics::SpawnSound2D(P.Display.Get(),Tone,S.Volume*.01f);
			}
		}
	}

	bool Available(FPaperPhone& P, const FPhonePrint& Item)
	{
		if (P.Owns(Item)) return false;
		if (Item.Price>P.Prefs.Cash) P.Notice = TEXT("Not enough cash");
		else if (P.UsedMB()+Item.MB > int64(P.CapacityGB)*1000) P.Notice = TEXT("Storage full");
		else if (const TCHAR* Why=P.Blocked()) P.Notice=Why;
		else return true;
		return false;
	}

	bool TypingPhone(AViceVersaPlayerCharacter* Player)
	{
		const FPaperPhone* P=RetailSessions().Find(Player);
		return P && P->bRaised && P->Page==EPhonePage::Compose;
	}

	void TypePhone(FPaperPhone& P, TCHAR Ch)
	{
		FString& Draft=P.Draft(P.Prefs);
		P.Notice.Reset();
		if (Ch=='\b')
		{
			if (!Draft.IsEmpty()) Draft.LeftChopInline(1);
		}
		else if (Draft.Len()>=60) P.Notice=TEXT("60 character limit");
		else Draft.AppendChar(Draft.IsEmpty() ? FChar::ToUpper(Ch) : FChar::ToLower(Ch));
		P.bRefresh=true;
	}

	bool TypeKey(FPaperPhone& P, FKey Key)
	{
		if (Key==EKeys::Enter) { SendText(P,P.Draft(P.Prefs),true); return true; }
		if (Key==EKeys::BackSpace) { TypePhone(P,'\b'); return true; }
		if (Key==EKeys::SpaceBar) { TypePhone(P,' '); return true; }
		if (Key==EKeys::Period) { TypePhone(P,'.'); return true; }
		if (Key==EKeys::Comma) { TypePhone(P,','); return true; }
		const FString Name=Key.ToString();
		if (Name.Len()==1 && FChar::IsAlpha(Name[0])) { TypePhone(P,Name[0]); return true; }
		const FKey Digits[]={EKeys::Zero,EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::Nine};
		for (int32 I=0; I<10; ++I)
		{
			if (Key==Digits[I]) { TypePhone(P,'0'+I); return true; }
		}
		return false;
	}

	void PressPhone(FPaperPhone& P, int32 Index, int32 Direction)
	{
		P.bRefresh = true;
		P.Notice.Reset();
		const FPhonePrint& Item = P.Prints[P.Pick];
		FPhonePrefs S = P.Prefs;
		switch (P.Page)
		{
			case EPhonePage::Lock:
				if (Index==1) LowerPhone(P);
				else if (S.Digest.IsEmpty()) P.Open(EPhonePage::Home);
				else SetCodeStep(P,ECodeStep::Unlock);
				break;
			case EPhonePage::Home:
				if (Index==0)
				{
					P.Peer=0;
					P.Open(P.Line==ECallState::Ringing ? EPhonePage::Ring : EPhonePage::Calls);
				}
				else if (Index==1) P.Open(EPhonePage::Inbox);
				else if (Index==2) P.Open(EPhonePage::Wallet,S.Remaining>0 && !S.bRepaid ? 1 : 0);
				else if (Index==3) P.Open(EPhonePage::Directory);
				else if (Index==4) P.Open(EPhonePage::Settings);
				else if (Index==5) BrowsePrints(P,false);
				else if (Index==6) P.Open(EPhonePage::Lock);
				else LowerPhone(P);
				break;
			case EPhonePage::Outlets:
				if (P.Stores.IsValidIndex(Index)) P.Pin=Index;
				else BackPhone(P);
				break;
			case EPhonePage::Desk:
				if (Index==0) P.Open(EPhonePage::Compare);
				else if (Index==3) LowerPhone(P);
				else { P.Offer=Index==1 ? SimOffer : PlanOffer; P.Open(EPhonePage::Checkout); }
				break;
			case EPhonePage::Compare:
				if (!P.Handsets.IsValidIndex(Index)) BackPhone(P);
				else if (P.Handsets[Index].Key==P.Model) P.Notice=TEXT("Already equipped");
				else { P.Offer=Index; P.Open(EPhonePage::Checkout); }
				break;
			case EPhonePage::Checkout:
				if (Index==0) BackPhone(P);
				else BuyAtStore(P);
				break;
			case EPhonePage::Receipt:
				if (Index==0 || P.Stores[P.Site].bSimOnly) LowerPhone(P);
				else P.Open(EPhonePage::Desk);
				break;
			case EPhonePage::Wallet:
				if (Index==3) BackPhone(P);
				else if (Index==2)
				{
					if (P.Stores.IsEmpty() || !P.Shopper.IsValid()) { P.Notice=TEXT("No stores nearby"); break; }
					P.MapPosition=P.Shopper->GetActorLocation();
					P.Pin=0;
					for (int32 I=1; I<P.Stores.Num(); ++I)
						if (FVector::DistSquared2D(P.MapPosition,P.Stores[I].Center)<FVector::DistSquared2D(P.MapPosition,P.Stores[P.Pin].Center)) P.Pin=I;
					P.Open(EPhonePage::Outlets,P.Pin);
				}
				else if (Index==1 && S.bRepaid) P.Notice=TEXT("Mike is paid");
				else if (!S.bSim || S.bFlight || (Index==1 && P.Blocked())) P.Notice=P.Blocked();
				else if (Index==0 && S.Remaining>0) P.Notice=TEXT("No bill due");
				else if (S.Cash<(Index==1 ? MikeDebt : P.Rate)) P.Notice=TEXT("Not enough cash");
				else P.Open(Index==1 ? EPhonePage::PayMike : EPhonePage::Renew);
				break;
			case EPhonePage::PayMike:
			case EPhonePage::Renew:
				if (Index==0) BackPhone(P);
				else Pay(P,P.Page==EPhonePage::PayMike);
				break;
			case EPhonePage::Calls:
				if (Index<2) { P.Peer=Index; Dial(P); }
				else if (Index==2)
				{
					P.Offset=0;
					P.Prefs.bMissed=false;
					WritePhone(P);
					P.Open(EPhonePage::Recent);
				}
				else BackPhone(P);
				break;
			case EPhonePage::Directory:
			case EPhonePage::Inbox:
				if (Index>=2) BackPhone(P);
				else
				{
					P.Peer=Index;
					if (P.Page==EPhonePage::Directory) P.Open(EPhonePage::Person);
					else VisitThread(P);
				}
				break;
			case EPhonePage::Person:
				if (Index==0) Dial(P);
				else if (Index==1) VisitThread(P);
				else BackPhone(P);
				break;
			case EPhonePage::Thread:
			case EPhonePage::Recent:
			{
				const bool bChat=P.Page==EPhonePage::Thread;
				if (bChat && Index==0)
				{
					P.bSymbols=false;
					P.Open(EPhonePage::Compose);
				}
				else if (bChat && Index==1)
				{
					if (P.Peer==0) SendText(P,TEXT("Call me"),false);
					else Dial(P);
				}
				else if (Index==P.Targets.Num()-1) BackPhone(P);
				else
				{
					TArray<FString> Entries;
					(bChat ? P.History(S) : S.CallRecords).ParseIntoArrayLines(Entries,true);
					const int32 Step=bChat ? 2 : 4;
					if (Index%2==0 && P.Offset+Step<Entries.Num()) P.Offset+=Step;
					else if (Index%2 && P.Offset>0) P.Offset-=Step;
					else P.Notice=Index%2 ? TEXT("Latest") : TEXT("Start of history");
				}
				break;
			}
			case EPhonePage::Compose:
				if (Index<26) TypePhone(P,(P.bSymbols ? SymbolKeys : LetterKeys)[Index]);
				else if (Index==26) P.bSymbols=!P.bSymbols;
				else if (Index==27) TypePhone(P,' ');
				else if (Index==28) TypePhone(P,'.');
				else if (Index==29) TypePhone(P,'\b');
				else if (Index==30) SendText(P,P.Draft(P.Prefs),true);
				else BackPhone(P);
				break;
			case EPhonePage::Ring:
				if (Index==0 && P.Line==ECallState::Ringing) ConnectLine(P,true);
				else EndLine(P);
				break;
			case EPhonePage::Voice:
				if (P.Line!=ECallState::Connected || Index==2) EndLine(P);
				else if (Index==0) Speak(P,P.Peer==0 ? TEXT("MikePlan") : TEXT("CarrierPlan"));
				else Speak(P,P.Peer==1 ? TEXT("CarrierBill") : S.bRepaid ? TEXT("MikeClear") : TEXT("MikeWallet"));
				break;
			case EPhonePage::Settings: PhoneSetting(P,Index,Direction); break;
			case EPhonePage::Storage: BackPhone(P); break;
			case EPhonePage::Shop:
				if (Index<2)
				{
					P.Pick = (P.Pick+(Index==1 ? 1 : -1)+P.Prints.Num()) % P.Prints.Num();
				}
				else if (Index==P.Targets.Num()-1) BackPhone(P);
				else if (P.Owns(Item))
				{
					if (Index==2) S.Lock = Item.Key;
					else S.Home = Item.Key;
					CommitPrefs(P,S);
				}
				else if (Available(P,Item)) P.Open(EPhonePage::Purchase);
				break;
			case EPhonePage::Purchase:
				if (Index==0) BackPhone(P);
				else if (Available(P,Item))
				{
					S.Cash -= Item.Price;
					S.Owned += TEXT(",") + Item.Key;
					if (CommitPrefs(P,S)) P.Open(EPhonePage::Shop,2);
				}
				break;
			case EPhonePage::Keypad: PressDigit(P,Index); break;
			case EPhonePage::CodeOptions:
				if (Index==0) SetCodeStep(P,ECodeStep::Create);
				else if (Index==1)
				{
					S.Digest.Reset();
					if (CommitPrefs(P,S)) BackPhone(P);
				}
				else BackPhone(P);
				break;
		}
	}

	int32 PhoneHit(APlayerController* PC, FPaperPhone& P, FVector2D& Point)
	{
		if (!PhonePoint(PC,P.Display.Get(),Point)) return INDEX_NONE;
		return P.Targets.IndexOfByPredicate([&Point](const FPhoneTarget& T)
		{
			const FVector2D D = Point-T.Position;
			return D.X>=0 && D.Y>=0 && D.X<T.Size.X && D.Y<T.Size.Y;
		});
	}

	void PhoneKey(AViceVersaPlayerCharacter* Player, FKey Key)
	{
		FPaperPhone* State = RetailSessions().Find(Player);
		APlayerController* PC = Cast<APlayerController>(Player->GetController());
		if (!State || !PC || Player->IsDriving() || UGameplayStatics::IsGamePaused(Player)) return;
		FPaperPhone& P = *State;
		if (!P.bRaised)
		{
			if ((Key==EKeys::Tab || Key==EKeys::Gamepad_DPad_Up) && BuildPhone(Player,P,PC))
			{
				P.Open(EPhonePage::Lock);
				P.bRaised = true;
				WritePhone(P);
			}
			return;
		}
		if (Key==EKeys::Tab) { LowerPhone(P); return; }
		if (P.LaunchTime>0.f) return;
		if (P.Page==EPhonePage::Compose && TypeKey(P,Key)) return;
		if (P.Lift<1.f || P.Targets.IsEmpty() || P.bRefresh) return;
		if (Key==EKeys::RightMouseButton || Key==EKeys::Gamepad_FaceButton_Right)
		{
			BackPhone(P);
			return;
		}
		const bool bUp = Key==EKeys::Gamepad_DPad_Up || Key==EKeys::Up;
		const bool bDown = Key==EKeys::Gamepad_DPad_Down || Key==EKeys::Down;
		const bool bLeft = Key==EKeys::Gamepad_DPad_Left || Key==EKeys::Left;
		const bool bRight = Key==EKeys::Gamepad_DPad_Right || Key==EKeys::Right;
		if (bUp || bDown || bLeft || bRight)
		{
			const int32 Sign = bUp || bLeft ? -1 : 1;
			P.Notice.Reset();
			P.bRefresh = true;
			if ((bLeft || bRight) && P.Page==EPhonePage::Settings && P.Focus<=4)
			{
				PhoneSetting(P,P.Focus,Sign);
				return;
			}
			if ((bLeft || bRight) && P.Page==EPhonePage::Shop && P.Focus<2)
			{
				P.Focus = bLeft ? 0 : 1;
				PressPhone(P,P.Focus,Sign);
				return;
			}
			const int32 Count = P.Targets.Num();
			const int32 Cols = P.Page==EPhonePage::Keypad || P.Page==EPhonePage::Home ? 3 : P.Page==EPhonePage::Compose ? 6 : P.Page==EPhonePage::Thread ? 2 : 1;
			if ((P.Page==EPhonePage::Compose || P.Page==EPhonePage::Home) && (bUp || bDown))
			{
				const int32 End = Count-2;
				if (P.Focus>=End) P.Focus = (bDown ? 0 : End-Cols)+(P.Focus==End ? 0 : Cols-1);
				else if ((bUp && P.Focus<Cols) || (bDown && P.Focus>=End-Cols)) P.Focus=End+int32(P.Focus%Cols >= Cols/2);
				else P.Focus+=Sign*Cols;
				return;
			}
			if (P.Page==EPhonePage::Shop && (bUp || bDown))
			{
				if (P.Focus<2) P.Focus = bDown ? 2 : Count-1;
				else if (P.Focus==Count-1) P.Focus = bDown ? 1 : 2;
				else P.Focus = bDown ? Count-1 : 1;
			}
			else P.Focus = (P.Focus+Sign*((bUp || bDown) ? Cols : 1)+Count)%Count;
			return;
		}
		int32 Index = P.Focus;
		int32 Direction = 1;
		if (Key==EKeys::LeftMouseButton)
		{
			FVector2D Point;
			Index = PhoneHit(PC,P,Point);
			if (Index==INDEX_NONE) return;
			if (P.Page==EPhonePage::Settings && Index<=1 && Point.X<451.) Direction = -1;
			P.Tap = Point;
		}
		else
		{
			if (Key!=EKeys::Gamepad_FaceButton_Bottom && Key!=EKeys::Enter)
			{
				if (P.Page!=EPhonePage::Keypad) return;
				const FKey Digits[] = { EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,
					EKeys::Seven,EKeys::Eight,EKeys::Nine,EKeys::BackSpace,EKeys::Zero };
				Index = INDEX_NONE;
				for (int32 I=0; I<11; ++I) if (Digits[I]==Key) Index=I;
			}
			if (!P.Targets.IsValidIndex(Index)) return;
			P.Tap = P.Targets[Index].Position + P.Targets[Index].Size*.5;
		}
		P.Focus = Index;
		P.PressTime = .085f;
		if (P.Page==EPhonePage::Home && Index<6)
		{
			P.LaunchIndex=Index;
			P.LaunchTime=P.Equipped()->LaunchMS*.001f;
			P.bRefresh=true;
			if (P.LaunchTime>0.f) return;
		}
		PressPhone(P,Index,Direction);
	}

	void OpenCounter(FPaperPhone& P)
	{
		P.bAwaitUnlock=false;
		if (!P.InStore()) return;
		const auto& Shop=P.Stores[P.Site];
		const FVector V=Shop.LocalPoint(P.Shopper->GetActorLocation());
		if (Shop.bSimOnly || (V.X>246 && V.Y<-65))
		{
			P.Offer=SimOffer;
			P.Open(EPhonePage::Checkout);
		}
		else if (V.X<-85 && V.Y<90)
			P.Open(EPhonePage::Compare,FMath::Clamp(FMath::RoundToInt((V.X+335)/102),0,2));
		else P.Open(EPhonePage::Desk);
	}

	bool TryStore(AViceVersaPlayerCharacter* Player)
	{
		if (Player->IsDriving() || UGameplayStatics::IsGamePaused(Player)) return false;
		FPaperPhone* State=RetailSessions().Find(Player);
		if (!State || State->Handsets.Num()!=3) return false;
		FPaperPhone& P=*State;
		const FVector Point=Player->GetActorLocation();
		const int32 Site=P.Stores.IndexOfByPredicate([&](const FVVOutlet& S){ return S.Contains(Point); });
		if (Site==INDEX_NONE) return false;
		if (P.Line!=ECallState::Idle || P.Page==EPhonePage::Compose || P.Page==EPhonePage::Keypad) return true;
		if (!P.bRaised) PhoneKey(Player,EKeys::Tab);
		if (!P.bRaised) return true;
		P.Site=Site;
		if (P.Page==EPhonePage::Lock && !P.Prefs.Digest.IsEmpty())
		{
			P.bAwaitUnlock=true;
			SetCodeStep(P,ECodeStep::Unlock);
		}
		else OpenCounter(P);
		return true;
	}

	void StepPhone(AViceVersaPlayerCharacter* Player, float Delta)
	{
		FPaperPhone* Phone = RetailSessions().Find(Player);
		if (!Phone || (!Phone->bRaised && !Phone->bInView))
		{
			return;
		}
		APlayerController* PC = Cast<APlayerController>(Player->GetController());
		if (!PC || !PC->IsLocalController())
		{
			return;
		}
		if (!Phone->bInView)
		{
			if (!BuildPhone(Player, *Phone, PC))
			{
				Phone->bRaised = false;
				return;
			}
			USpringArmComponent* Arm = Player->FindComponentByClass<USpringArmComponent>();
			Phone->ArmLength = Arm->TargetArmLength;
			Phone->SocketOffset = Arm->SocketOffset;
			Phone->TargetOffset = Arm->TargetOffset;
			Phone->bArmCollision = Arm->bDoCollisionTest;
			Phone->WalkSpeed = Player->GetCharacterMovement()->MaxWalkSpeed;
			Player->GetCharacterMovement()->MaxWalkSpeed = 135.f;
			Arm->TargetArmLength = 0.f;
			Arm->TargetOffset = FVector(0, 0, Player->BaseEyeHeight);
			Arm->SocketOffset = FVector::ZeroVector;
			Arm->bDoCollisionTest = false;
			Phone->Rig->SetVisibility(true, true);
			PhoneCursor(PC, true);
			Phone->bInView = true;
			Phone->DisplayMinute = -1;
		}
		if (Phone->bRaised)
		{
			if (Phone->LaunchTime>0.f)
			{
				Phone->LaunchTime=FMath::Max(0.f,Phone->LaunchTime-Delta);
				if (Phone->LaunchTime==0.f && Phone->Page==EPhonePage::Home) PressPhone(*Phone,Phone->LaunchIndex,1);
			}
			if (Phone->bAwaitUnlock)
			{
				if (!Phone->InStore()) Phone->bAwaitUnlock=false;
				else if (Phone->Page==EPhonePage::Home) OpenCounter(*Phone);
				else if (Phone->Page!=EPhonePage::Keypad) Phone->bAwaitUnlock=false;
			}
			if (Phone->Shopping() && !Phone->InStore()) Phone->Open(EPhonePage::Home);
			if (Phone->Page==EPhonePage::Outlets && FVector::DistSquared2D(Phone->MapPosition,Player->GetActorLocation())>2500.)
			{
				Phone->MapPosition=Player->GetActorLocation();
				Phone->bRefresh=true;
			}
		}
		const bool bTapping = Phone->PressTime > 0.f;
		Phone->PressTime = FMath::Max(0.f, Phone->PressTime - Delta);
		if (!bTapping)
		{
			Phone->Lift = FMath::Clamp(Phone->Lift + Delta * (Phone->bRaised ? 3.65f : -4.6f), 0.f, 1.f);
		}
		if (!Phone->bRaised && Phone->Lift <= 0.f)
		{
			StowPhone(Player, *Phone);
			return;
		}

		// Six held poses, with a one-frame overshoot as the wrists settle.
		static const float Poses[] = {0.f, .25f, .55f, .84f, 1.025f, 1.f};
		const float Raise = Poses[FMath::Clamp(FMath::FloorToInt(Phone->Lift * 5.f), 0, 5)];
		int32 Width = 0, Height = 0;
		PC->GetViewportSize(Width, Height);
		const float Scale = Width > 0 ? FMath::Clamp(1.77778f * Height / Width, .44f, 1.38f) : 1.f;
		Phone->Rig->SetRelativeScale3D(FVector(Scale));
		Phone->Rig->SetRelativeLocationAndRotation(
			FVector(Phone->Page==EPhonePage::Lock ? 28.f : 24.f, 1.2f * Scale, (-.45f - (1.f - Raise) * 25.f) * Scale),
			FRotator(-3.f - (1.f - Raise) * 18.f, 1.5f, -2.f - (1.f - Raise) * 8.f));
		const float ScreenWidth = Phone->Display->GetRelativeScale3D().X;
		const FVector Touch(-.1f, (Phone->Tap.X-300.)*ScreenWidth-4.5f, (540.-Phone->Tap.Y)*ScreenWidth+4.1f);
		Phone->Finger->SetRelativeLocation(bTapping ? Touch : FVector::ZeroVector);
		UUserWidget* Face = Phone->Display->GetUserWidgetObject();
		if (Face)
		{
			const int32 Minute = Phone->Clock.IsValid() ? FMath::FloorToInt(Phone->Clock->GetTimeOfDay() * 60.f) : 0;
			float MX = 0, MY = 0;
			if (Phone->Lift<1.f && PC->GetMousePosition(MX,MY)) Phone->LastMouse=FVector2D(MX,MY);
			if (Phone->Lift>=1.f && PC->GetMousePosition(MX,MY) && Phone->LastMouse!=FVector2D(MX,MY))
			{
				Phone->LastMouse = FVector2D(MX,MY);
				FVector2D Point;
				const int32 Hover = PhoneHit(PC,*Phone,Point);
				if (Hover!=INDEX_NONE && Hover!=Phone->Focus && !Phone->bRefresh)
				{
					Phone->Focus = Hover;
					Phone->bRefresh = true;
				}
			}
			if (Phone->bRefresh)
			{
				FPaperScreen{*Phone,Face}.Paint(Minute);
			}
			else if (Minute!=Phone->DisplayMinute)
			{
				// Only the clock changes as the day progresses.
				const FName ClockName = Phone->Page==EPhonePage::Lock ? TEXT("Ink2") : TEXT("Ink0");
				if (UTextBlock* Label = Cast<UTextBlock>(Face->GetWidgetFromName(ClockName)))
				{
					Label->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"),Minute/60,Minute%60)));
					Phone->Display->RequestRenderUpdate();
				}
				Phone->DisplayMinute = Minute;
			}
		}
		const float Forward = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
		const float Right = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
		if (FMath::Abs(Forward) > .12f)
		{
			Player->AddMovementInput(Player->GetActorForwardVector(), Forward);
		}
		if (FMath::Abs(Right) > .12f)
		{
			Player->AddMovementInput(Player->GetActorRightVector(), Right);
		}
	}
}

namespace
{
	// The paper pause menu. Live Coding cannot add header members, so the menu that
	// is on screen and the class to build it from live here. The viewport owns the
	// widget, so a weak pointer is enough.
	TWeakObjectPtr<UUserWidget> PaperPauseWidget;
	// True from the open call until the menu leaves the screen, even after the
	// widget itself is gone, so Tick can resume a game the menu left paused.
	bool bPaperPauseOpen = false;
	const TCHAR* PaperPauseWidgetPath = TEXT("/Game/ViceVersa/UI/WBP_PauseMenu.WBP_PauseMenu_C");

	// A soft blur of the paused picture. It is a post-process blendable on the
	// follow camera, added while the menu is open and taken off when it closes,
	// so the running game keeps its sharp paper look.
	TWeakObjectPtr<UCameraComponent> PauseBlurCamera;
	// Weak on purpose: the blendable holds the material while the menu is open, and
	// a weak pointer cannot go stale between pauses.
	TWeakObjectPtr<UMaterialInterface> PauseBlurMaterial;

	void SetPauseBlur(AViceVersaPlayerCharacter* Character, bool bOn)
	{
		if (!bOn)
		{
			// The camera that took the blur clears it, so a close still works when
			// the pawn is already gone.
			UMaterialInterface* Material = PauseBlurMaterial.Get();
			if (UCameraComponent* Blurred = PauseBlurCamera.Get())
			{
				Blurred->PostProcessSettings.WeightedBlendables.Array.RemoveAll(
					[Material](const FWeightedBlendable& Entry)
					{
						return Material != nullptr && Entry.Object == Material;
					});
			}
			PauseBlurCamera.Reset();
			PauseBlurMaterial.Reset();
			return;
		}

		UCameraComponent* Camera = Character ? Character->FindComponentByClass<UCameraComponent>() : nullptr;
		if (!Camera || PauseBlurCamera.Get() == Camera)
		{
			return;
		}

		PauseBlurMaterial = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Game/ViceVersa/Materials/M_VV_PauseBlur.M_VV_PauseBlur"));
		UMaterialInterface* Material = PauseBlurMaterial.Get();
		if (!Material)
		{
			UE_LOG(LogTemp, Warning, TEXT("ViceVersa pause: blur material did not load"));
			return;
		}

		// Three passes of the same blur stack into a wide, smooth backdrop, which is
		// cheaper than one huge kernel and hides the taps.
		for (int32 Pass = 0; Pass < 3; ++Pass)
		{
			Camera->PostProcessSettings.WeightedBlendables.Array.Add(
				FWeightedBlendable(1.0f, Material));
		}
		PauseBlurCamera = Camera;
	}

	// Where Retry Checkpoint puts the player: the place the mission started, and
	// later any actor tagged Checkpoint that the player walks through.
	FVector PaperCheckpointLocation = FVector::ZeroVector;
	FRotator PaperCheckpointRotation = FRotator::ZeroRotator;
	bool bPaperCheckpointSet = false;
	TArray<TWeakObjectPtr<AActor>> PaperCheckpointZones;

	void SetPaperCheckpoint(const FVector& Location, const FRotator& Rotation)
	{
		PaperCheckpointLocation = Location;
		PaperCheckpointRotation = Rotation;
		bPaperCheckpointSet = true;
	}

	// The buttons on the menu close it on their own (their OnClicked removes the
	// widget), so "open" means "on screen", not "we built one".
	bool IsPaperPauseOpen()
	{
		return PaperPauseWidget.IsValid() && PaperPauseWidget->IsInViewport();
	}

	void ClosePaperPause(APlayerController* Controller)
	{
		VVOptions::Dismiss();
		SetPauseBlur(Cast<AViceVersaPlayerCharacter>(Controller ? Controller->GetPawn() : nullptr), false);

		if (PaperPauseWidget.IsValid())
		{
			PaperPauseWidget->RemoveFromParent();
		}
		PaperPauseWidget.Reset();
		bPaperPauseOpen = false;

		if (Controller)
		{
			UGameplayStatics::SetGamePaused(Controller->GetWorld(), false);
			Controller->SetInputMode(FInputModeGameOnly());
			Controller->SetShowMouseCursor(false);
			if (FPaperPhone* Phone = RetailSessions().Find(Cast<AViceVersaPlayerCharacter>(Controller->GetPawn())))
			{
				if (Phone->bInView)
				{
					PhoneCursor(Controller, true);
				}
			}
		}
	}

	void OpenPaperPause(APlayerController* Controller, AViceVersaPlayerCharacter* Character)
	{
		if (!Controller || IsPaperPauseOpen())
		{
			return;
		}

		UClass* WidgetClass = LoadClass<UUserWidget>(nullptr, PaperPauseWidgetPath);
		if (!WidgetClass)
		{
			UE_LOG(LogTemp, Warning, TEXT("ViceVersa pause: %s did not load"), PaperPauseWidgetPath);
			return;
		}

		UUserWidget* Menu = CreateWidget<UUserWidget>(Controller, WidgetClass);
		if (!Menu)
		{
			return;
		}

		Menu->AddToViewport(100);
		PaperPauseWidget = Menu;
		bPaperPauseOpen = true;
		UGameplayStatics::SetGamePaused(Controller->GetWorld(), true);

		// GameAndUI, not UIOnly: the pawn must still receive Escape so the same key
		// closes the menu, and the buttons still take the mouse.
		FInputModeGameAndUI Mode;
		Mode.SetWidgetToFocus(Menu->TakeWidget());
		Mode.SetHideCursorDuringCapture(false);
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		Controller->SetInputMode(Mode);
		Controller->SetShowMouseCursor(true);

		// The existing pause rows are the only entry points for these actions.
		if (Character && Menu->WidgetTree)
		{
			if (UButton* Settings = Cast<UButton>(Menu->WidgetTree->FindWidget(TEXT("RowSettings"))))
			{
				Settings->OnClicked.Clear();
				Settings->OnClicked.AddDynamic(Character, &AViceVersaPlayerCharacter::OpenGameSettings);
			}
			if (UButton* Retry = Cast<UButton>(Menu->WidgetTree->FindWidget(TEXT("RetryButton"))))
			{
				Retry->OnClicked.AddDynamic(Character, &AViceVersaPlayerCharacter::RetryFromPaperPause);
			}
			if (UButton* Restart = Cast<UButton>(Menu->WidgetTree->FindWidget(TEXT("RestartButton"))))
			{
				Restart->OnClicked.AddDynamic(Character, &AViceVersaPlayerCharacter::RestartFromPaperPause);
			}
		}

		// The blur goes on after the menu is up, so the first paused frame is soft.
		SetPauseBlur(Character, VVOptions::PauseBlur());

		UE_LOG(LogTemp, Display, TEXT("ViceVersa pause: menu open"));
	}

	// The first eight slots are paper props. The phone is a shortcut to the live handset.
	struct FPaperChoice
	{
		const TCHAR* Label;
		const TCHAR* Type;
		float Size;
	};
	const FPaperChoice Choices[] = {
		{TEXT("Unarmed"), TEXT("HANDS"), 0},       {TEXT("Squirt Gun"), TEXT("SIDEARM"), 52},
		{TEXT("Home Run"), TEXT("BAT"), 88},       {TEXT("Splash"), TEXT("WATER BALLOON"), 39},
		{TEXT("Foam Rush"), TEXT("BLASTER"), 78},  {TEXT("Plunger"), TEXT("MELEE"), 74},
		{TEXT("Bubbles"), TEXT("BUBBLE JET"), 63}, {TEXT("Flip-Flop"), TEXT("THROWABLE"), 44},
		{TEXT("Phone"), TEXT("HANDSET"), 0},       {TEXT("Milkshake"), TEXT("DRINK"), 38},
		{TEXT("Skateboard"), TEXT("BOARD"), 75},   {TEXT("Pizza"), TEXT("SNACK"), 38},
		{TEXT("Radio"), TEXT("AUDIO"), 52},        {TEXT("Donut"), TEXT("SNACK"), 31},
		{TEXT("Snapshot"), TEXT("CAMERA PROP"), 43},{TEXT("Ducky"), TEXT("TOY"), 39}
	};
	constexpr int32 PhoneShortcut = 8;

	struct FPaperWheel
	{
		TWeakObjectPtr<UUserWidget> Panel;
		TWeakObjectPtr<UWidgetComponent> Cutout;
		TWeakObjectPtr<APlayerController> Owner;
		FKey HeldKey;
		FVector2D Mouse;
		double Opened = 0.;
		float OldSpeed = 1.f;
		int32 Equipped = 0, Pick = 0, LastPaint = -1, Width = 0, Height = 0;
		bool bPad = false, bOpen = false;

		static UTexture2D* Art(const FString& Id)
		{
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/UI/Wheel/T_Wheel_%s.T_Wheel_%s"),*Id,*Id);
			return LoadObject<UTexture2D>(nullptr,*Path);
		}

		void Draw(APlayerController* PC)
		{
			UUserWidget* View=Panel.Get();
			if (!View) return;
			int32 W=0,H=0;
			PC->GetViewportSize(W,H);
			if (W<=0 || H<=0) return;
			const double Age=FPlatformTime::Seconds()-Opened;
			const int32 Pose=Age<.052 ? 0 : Age<.108 ? 1 : 2;
			const int32 Frame=Pick+16*(Pose+3*int32(bPad));
			if (Frame==LastPaint && W==Width && H==Height) return;
			LastPaint=Frame;
			Width=W; Height=H;
			const float DPI=FMath::Max(.1f,UWidgetLayoutLibrary::GetViewportScale(PC));
			const float Scale=FMath::Min(W,H)/(1000.f*DPI)*(Pose==0 ? .89f : Pose==1 ? 1.025f : 1.f);
			const bool Items=Pick>=8;
			const uint32 Dark=0x142437, Cream=0xFFF4D8, Teal=0x50E3CB, Coral=0xB33E29;
			auto Place=[Scale](UWidget* Widget,float X,float Y,float SX,float SY,int32 Layer)
			{
				auto* Slot=CastChecked<UCanvasPanelSlot>(Widget->Slot);
				Slot->SetAnchors(FAnchors(.5f,.5f));
				Slot->SetAlignment(FVector2D(.5,.5));
				Slot->SetPosition(FVector2D(X*Scale,Y*Scale));
				Slot->SetSize(FVector2D(SX*Scale,SY*Scale));
				Slot->SetZOrder(Layer);
			};
			auto Card=[&](FName Name,const FString& Sprite,float X,float Y,float SX,float SY,int32 Layer,FLinearColor Tint=FLinearColor::White)
			{
				auto* Image=CastChecked<UImage>(View->GetWidgetFromName(Name));
				Place(Image,X,Y,SX,SY,Layer);
				if (!Sprite.IsEmpty()) Image->SetBrushFromTexture(Art(Sprite));
				Image->SetColorAndOpacity(Tint);
				return Image;
			};
			auto Caption=[&](FName Name,const FString& Text,float X,float Y,float Size,uint32 Color)
			{
				auto* Block=CastChecked<UTextBlock>(View->GetWidgetFromName(Name));
				const float TextScale=Size*Scale/48.f;
				Place(Block,X,Y,1400/Scale,78/Scale,15);
				Block->SetRenderScale(FVector2D(TextScale,TextScale));
				Block->SetJustification(ETextJustify::Center);
				Block->SetColorAndOpacity(FSlateColor(Dye(Color)));
				Block->SetText(FText::FromString(Text));
			};
			// Blur the world below the HUD, keeping every cut edge and label crisp.
			Place(View->GetWidgetFromName(TEXT("WorldBlur")),0,0,W/(DPI*Scale)+4,H/(DPI*Scale)+4,-1);
			Card(TEXT("Shade"),TEXT(""),0,0,W/(DPI*Scale)+4,H/(DPI*Scale)+4,0,FLinearColor(.01f,.024f,.048f,.32f));
			Card(TEXT("Ring"),TEXT("Ring"),0,0,768,768,1);
			Card(TEXT("Focus"),TEXT("Focus"),0,0,768,768,2)->SetRenderTransformAngle(45.f*(Pick%8));
			for (int32 I=0; I<8; ++I)
			{
				const int32 Index=I+(Items ? 8 : 0);
				const bool Hot=Index==Pick;
				const float Angle=PI*I/4.f, Radius=Hot ? 271 : 253;
				const float Side=Hot ? 168 : 137;
				Card(*FString::Printf(TEXT("Icon%d"),I),FString::Printf(TEXT("%02d"),Index),
					FMath::Sin(Angle)*Radius,-FMath::Cos(Angle)*Radius,Side,Side,3);
			}
			Card(TEXT("LeftTab"),TEXT("Tab"),-140,-425,237,66,4,Dye(Items ? Dark : Teal));
			Card(TEXT("RightTab"),TEXT("Tab"),140,-425,237,66,4,Dye(Items ? Teal : Dark));
			Card(TEXT("SwapTab"),TEXT("Tab"),0,-427,76,60,5);
			Caption(TEXT("LeftLabel"),TEXT("WEAPONS"),-139,-428,26,Items ? Cream : Dark);
			Caption(TEXT("RightLabel"),TEXT("ITEMS"),142,-428,26,Items ? Dark : Cream);
			Caption(TEXT("SwapLabel"),bPad ? TEXT("RB") : TEXT("E"),0,-430,24,Dark);
			Caption(TEXT("Category"),Choices[Pick].Type,0,-45,18,Coral);
			Caption(TEXT("PickName"),Choices[Pick].Label,0,0,Pick==10 ? 30 : 33,Dark);
			const bool Phone=Pick==PhoneShortcut;
			const auto* Character=Cast<AViceVersaPlayerCharacter>(PC->GetPawn());
			const bool OnFoot=Character && !Character->IsDriving();
			const TCHAR* Action=Phone ? (OnFoot ? TEXT("OPEN") : TEXT("ON FOOT ONLY")) :
				Pick==Equipped ? TEXT("EQUIPPED") : TEXT("EQUIP");
			Caption(TEXT("EquipStatus"),Action,0,70,19,Dark);
			Card(TEXT("Footer"),TEXT("Tab"),0,432,750,66,5,Dye(Dark));
			Caption(TEXT("Hint"),bPad ? TEXT("R STICK   Select      A   Confirm      B   Cancel") :
				TEXT("Mouse   Select      Release Q   Confirm      RMB   Cancel"),0,429,20,Cream);
		}

		void SetProp(AViceVersaPlayerCharacter* Player, APlayerController* PC)
		{
			if (!Equipped)
			{
				if (Cutout.IsValid()) Cutout->SetVisibility(false);
				return;
			}
			if (!Cutout.IsValid())
			{
				UClass* Class=LoadClass<UUserWidget>(nullptr,TEXT("/Game/ViceVersa/UI/Wheel/WBP_GearCutout.WBP_GearCutout_C"));
				if (!ensure(Class)) return;
				UUserWidget* Prop=CreateWidget<UUserWidget>(PC,Class);
				if (!ensure(Prop)) return;
				auto* Card=NewObject<UWidgetComponent>(Player,TEXT("EquippedPaperProp"));
				Card->SetupAttachment(Player->GetRootComponent());
				Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Card->SetCanEverAffectNavigation(false);
				Card->SetCastShadow(false);
				Card->SetWidgetSpace(EWidgetSpace::World);
				Card->SetBlendMode(EWidgetBlendMode::Masked);
				Card->SetDrawSize(FVector2D(320,320));
				Card->SetManuallyRedraw(true);
				Card->RegisterComponent();
				Card->SetWidget(Prop);
				Cutout=Card;
			}
			auto* Prop=CastChecked<UImage>(Cutout->GetUserWidgetObject()->GetWidgetFromName(TEXT("Prop")));
			Prop->SetBrushFromTexture(Art(FString::Printf(TEXT("%02d"),Equipped)));
			Cutout->SetRelativeScale3D(FVector(Choices[Equipped].Size/320.f));
			Cutout->RequestRenderUpdate();
		}

		void ShowProp(AViceVersaPlayerCharacter* Player,UCameraComponent* Camera,bool Visible)
		{
			if (!Cutout.IsValid()) return;
			const bool Show=Visible && Equipped && !Player->IsDriving();
			if (Cutout->IsVisible()!=Show) Cutout->SetVisibility(Show);
			if (!Show) return;
			const FVector Feet=Player->GetActorLocation()-FVector::UpVector*Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			const FVector Front=Camera->GetForwardVector();
			const FVector Right=Camera->GetRightVector();
			const FVector Up=Camera->GetUpVector();
			const float Grip=Choices[Equipped].Size;
			Cutout->SetWorldLocationAndRotation(Feet+Right*(37+.16*Grip)+Up*(46+.22*Grip)-Front*4.,
				FRotationMatrix::MakeFromXZ(-Front,Up).ToQuat());
		}
	};

	// The loaded editor module may still own sessions with the pre-patch layout.
	auto& PaperWheels()
	{
		static TMap<TWeakObjectPtr<AViceVersaPlayerCharacter>, FPaperWheel> Sessions;
		return Sessions;
	}

	bool WheelUp(AViceVersaPlayerCharacter* Player)
	{
		const auto* Wheel=PaperWheels().Find(Player);
		return Wheel && Wheel->bOpen;
	}

	void LoadWheel(AViceVersaPlayerCharacter* Player)
	{
		for (auto It=PaperWheels().CreateIterator(); It; ++It)
			if (!It.Key().IsValid()) It.RemoveCurrent();
		auto& Wheel=PaperWheels().Add(Player);
		int32 Saved=0;
		if (auto* Record=PhoneRecord())
			PhoneField<FIntProperty>(Record,TEXT("CarrySlot"),Saved,false);
		if (Saved>0 && Saved<UE_ARRAY_COUNT(Choices) && Saved!=PhoneShortcut)
		{
			Wheel.Equipped=Saved;
			if (auto* PC=Cast<APlayerController>(Player->GetController())) Wheel.SetProp(Player,PC);
		}
	}

	void CloseWheel(AViceVersaPlayerCharacter* Player,bool Confirm)
	{
		auto* Wheel=PaperWheels().Find(Player);
		if (!Wheel || !Wheel->bOpen) return;
		auto& W=*Wheel;
		W.bOpen=false;
		if (W.Panel.IsValid()) W.Panel->SetVisibility(ESlateVisibility::Collapsed);
		UGameplayStatics::SetGlobalTimeDilation(Player,W.OldSpeed);
		SetPauseBlur(Player,false);
		APlayerController* PC=W.Owner.Get();
		if (!PC) return;
		PhoneCursor(PC,false);
		if (!Confirm || W.Pick==W.Equipped) return;
		if (W.Pick==PhoneShortcut)
		{
			if (!Player->IsDriving()) PhoneKey(Player,EKeys::Tab);
			return;
		}
		auto* Record=PhoneRecord();
		if (!Record || !PhoneField<FIntProperty>(Record,TEXT("CarrySlot"),W.Pick,true)
			|| !UGameplayStatics::SaveGameToSlot(Record,PhoneSlot,0))
		{
			UE_LOG(LogTemp,Warning,TEXT("VV wheel could not save selection"));
			return;
		}
		W.Equipped=W.Pick;
		W.SetProp(Player,PC);
		UE_LOG(LogTemp,Log,TEXT("VV wheel equipped %s"),Choices[W.Pick].Label);
	}

	void OpenWheel(AViceVersaPlayerCharacter* Player,FKey Key)
	{
		auto* PC=Cast<APlayerController>(Player->GetController());
		const auto* Phone=RetailSessions().Find(Player);
		if (!PC || !PC->IsLocalController() || !Phone || Phone->bRaised || Phone->bInView
			|| UGameplayStatics::IsGamePaused(Player) || WheelUp(Player)) return;
		auto& W=PaperWheels().FindOrAdd(Player);
		if (!W.Panel.IsValid())
		{
			UClass* Class=LoadClass<UUserWidget>(nullptr,TEXT("/Game/ViceVersa/UI/Wheel/WBP_ViceWheel.WBP_ViceWheel_C"));
			if (!ensure(Class)) return;
			W.Panel=CreateWidget<UUserWidget>(PC,Class);
			if (!ensure(W.Panel.IsValid())) return;
			W.Panel->AddToViewport(25);
		}
		W.Panel->SetVisibility(ESlateVisibility::HitTestInvisible);
		W.Owner=PC;
		W.bOpen=true;
		W.HeldKey=Key;
		W.bPad=Key==EKeys::Gamepad_LeftShoulder;
		W.Pick=W.Equipped;
		W.Opened=FPlatformTime::Seconds();
		W.LastPaint=-1;
		W.OldSpeed=UGameplayStatics::GetGlobalTimeDilation(Player);
		W.Draw(PC);
		W.Mouse=FVector2D(W.Width/2,W.Height/2);
		PhoneCursor(PC,!W.bPad);
		if (!W.bPad) PC->SetMouseLocation(W.Width/2,W.Height/2);
		SetPauseBlur(Player,true);
		UGameplayStatics::SetGlobalTimeDilation(Player,W.OldSpeed*.15f);
		UE_LOG(LogTemp,Log,TEXT("VV wheel open: %s"),Choices[W.Pick].Label);
	}

	void WheelInput(AViceVersaPlayerCharacter* Player,FKey Key)
	{
		FPaperWheel* W=PaperWheels().Find(Player);
		if (!W || !W->bOpen) return;
		if (Key==EKeys::RightMouseButton || Key==EKeys::Gamepad_FaceButton_Right)
			CloseWheel(Player,false);
		else if (Key==EKeys::LeftMouseButton || Key==EKeys::Gamepad_FaceButton_Bottom || Key==EKeys::Enter)
			CloseWheel(Player,true);
		else if (Key==EKeys::E || Key==EKeys::Gamepad_RightShoulder)
			W->Pick=(W->Pick+8)%16;
		else if (Key==EKeys::MouseScrollUp || Key==EKeys::Left || Key==EKeys::Gamepad_DPad_Left)
			W->Pick=(W->Pick/8)*8+(W->Pick+7)%8;
		else if (Key==EKeys::MouseScrollDown || Key==EKeys::Right || Key==EKeys::Gamepad_DPad_Right)
			W->Pick=(W->Pick/8)*8+(W->Pick+1)%8;
		else if (Key==EKeys::Up || Key==EKeys::Gamepad_DPad_Up) W->Pick=(W->Pick/8)*8;
		else if (Key==EKeys::Down || Key==EKeys::Gamepad_DPad_Down) W->Pick=(W->Pick/8)*8+4;
	}

	void TickWheel(AViceVersaPlayerCharacter* Player)
	{
		auto* State=PaperWheels().Find(Player);
		if (!State) return;
		FPaperWheel& W=*State;
		auto* PC=Cast<APlayerController>(Player->GetController());
		if (PC && W.Equipped && !W.Cutout.IsValid()) W.SetProp(Player,PC);
		if (!W.bOpen) return;
		if (!PC || PC!=W.Owner.Get() || !PC->IsInputKeyDown(W.HeldKey) || !W.Panel.IsValid()
			|| !W.Panel->IsInViewport() || UGameplayStatics::IsGamePaused(Player))
		{
			CloseWheel(Player,false);
			return;
		}

		// Selection stays latched as the stick returns to its dead zone.
		FVector2D Aim(PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX),-PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY));
		bool Changed=Aim.SizeSquared()>.32*.32;
		if (!W.bPad && !Changed)
		{
			float X=0.f,Y=0.f;
			if (PC->GetMousePosition(X,Y) && W.Mouse!=FVector2D(X,Y))
			{
				W.Mouse=FVector2D(X,Y);
				Aim=W.Mouse-FVector2D(W.Width/2,W.Height/2);
				Changed=Aim.SizeSquared()>FMath::Square(.075*FMath::Min(W.Width,W.Height));
			}
		}
		if (Changed)
		{
			const int32 Slice=(FMath::RoundToInt(FMath::Atan2(Aim.X,-Aim.Y)*4./UE_DOUBLE_PI)+8)%8;
			W.Pick=(W.Pick/8)*8+Slice;
		}
		W.Draw(PC);
	}

	// Ocean coordinates are in cm. Water remains solid for vehicles and NPCs.
	// Only the swimmer ignores the two labelled surface meshes.
	struct FSeaSchool
	{
		int32 First=0,Count=0;
		float Seed=0,Scale=1;
		double Level=0;
		bool bLarge=false,bVisible=false;
		FVector Avoid=FVector::ZeroVector;
	};
	struct FSeaCell
	{
		double Floor[4]{};
		int32 Kind=0;
		TArray<FSeaSchool> Groups;
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Scenery;
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Shoal;
		void Clear()
		{
			for (auto& C:Scenery) if (C.IsValid()) C->DestroyComponent();
			for (auto& C:Shoal) if (C.IsValid()) C->DestroyComponent();
		}
	};
	struct FSeaDrop
	{
		TWeakObjectPtr<UStaticMeshComponent> Art;
		FVector Point, Speed;
		float Age, Duration;
		int32 Style;
	};
	struct FPaperSea
	{
		static constexpr double Line=-120.;
		static constexpr double Tile=3600.;
		TWeakObjectPtr<AViceVersaPlayerCharacter> Pawn;
		TWeakObjectPtr<AActor> Reef;
		TWeakObjectPtr<UCameraComponent> Camera;
		TWeakObjectPtr<USpringArmComponent> Boom;
		TWeakObjectPtr<UMaterialInterface> WaterTint;
		TWeakObjectPtr<UGameViewportClient> Port;
		TArray<TWeakObjectPtr<AActor>> Water;
		TMap<FIntPoint,FSeaCell> Cells;
		TArray<FSeaDrop> Spray;
		TSharedPtr<SWidget> Readout;
		TSharedPtr<STextBlock> Gauge;
		FIntPoint Active=FIntPoint(MAX_int32,MAX_int32);
		FVector Speed=FVector::ZeroVector;
		FVector OldSocket=FVector::ZeroVector;
		FRotator OldBoomRotation=FRotator::ZeroRotator;
		bool bOldInheritPitch=true;
		float OldLength=0, Age=0, Stroke=0, Breath=0, Pose=0, NextPose=0;
		bool bWet=false,bDive=false,bLens=false;
		int32 LastDepth=-1;
		static FIntPoint Address(FVector P)
		{
			return FIntPoint(FMath::RoundToInt((P.X-600.)/Tile),FMath::RoundToInt((P.Y+6680.)/Tile));
		}
		static FVector Center(FIntPoint K) { return FVector(600.+K.X*Tile,-6680.+K.Y*Tile,0); }
		static int32 Habitat(FIntPoint K)
		{
			if (K.Y==0 && K.X>=-1 && K.X<=1) return K.X==0?0:(K.X<0?1:2);
			if (K.Y==-1 && K.X>=-1 && K.X<=1) return K.X==0?3:(K.X<0?4:5);
			if (K==FIntPoint(-2,-1)) return 6;
			if (K==FIntPoint(2,-1)) return 7;
			const uint32 Seed=GetTypeHash(K);
			if (Seed%37==0) return (Seed&64)?6:3;
			if (Seed%13==1) return (Seed&128)?7:2;
			const float Shelf=FMath::PerlinNoise2D(FVector2D(K.X*.22+.33,K.Y*.22+.71));
			return Shelf<-.27f?4:(Shelf<-.09f?5:(Shelf<.18f?0:1));
		}
		static const TCHAR* Title(int32 H)
		{
			const TCHAR* Names[]={TEXT("Patch reef"),TEXT("Turtle grass"),TEXT("Limestone passage"),TEXT("Lost trawler"),
				TEXT("Blue channel"),TEXT("Sand flats"),TEXT("Split sloop"),TEXT("Window grotto"),
				TEXT("Shelf break"),TEXT("Continental slope"),TEXT("Midnight plain"),TEXT("Stone chimneys"),
				TEXT("Whale fall"),TEXT("Cold seep"),TEXT("Blue hole")};
			return Names[H];
		}
		void Bind(AViceVersaPlayerCharacter* P,UCameraComponent* Cam,USpringArmComponent* Arm)
		{
			Pawn=P;Camera=Cam;Boom=Arm;Port=P->GetWorld()->GetGameViewport();
			for (AActor* A:TActorRange<AActor>(P->GetWorld()))
			{
				if (!A->ActorHasTag(TEXT("VV_SwimmableOcean"))) continue;
				Water.Add(A);
				P->GetCapsuleComponent()->IgnoreActorWhenMoving(A,true);
				TInlineComponentArray<UStaticMeshComponent*> Surfaces(A);
				for (UStaticMeshComponent* S:Surfaces) S->SetCollisionResponseToChannel(ECC_Camera,ECR_Ignore);
			}
			if (!Water.Num()) return;
			FActorSpawnParameters Params;
			Params.ObjectFlags|=RF_Transient;
			Reef=P->GetWorld()->SpawnActor<AActor>(AActor::StaticClass(),FTransform::Identity,Params);
			if (Reef.IsValid()) Reef->Tags.Add(TEXT("VV_ReefStream"));
			UE_LOG(LogTemp,Display,TEXT("VV Ocean: %d surface actors, paper reef ready"),Water.Num());
		}
		void Tint(bool bOn)
		{
			if (bOn==bLens || !Camera.IsValid()) return;
			if (bOn && !WaterTint.IsValid()) WaterTint=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/ViceVersa/Ocean/M_BelowSea.M_BelowSea"));
			auto& Blends=Camera->PostProcessSettings.WeightedBlendables.Array;
			if (bOn && WaterTint.IsValid()) Blends.Add(FWeightedBlendable(1.f,WaterTint.Get()));
			else Blends.RemoveAll([this](const FWeightedBlendable& E){return E.Object==WaterTint.Get();});
			bLens=bOn;
		}
		void Stop()
		{
			if (Readout && Port.IsValid()) Port->RemoveViewportWidgetContent(Readout.ToSharedRef());
			Gauge.Reset(); Readout.Reset();
			if (bWet && Boom.IsValid())
			{
				Boom->TargetArmLength=OldLength;
				Boom->SocketOffset=OldSocket;
				Boom->bInheritPitch=bOldInheritPitch;
				Boom->SetRelativeRotation(OldBoomRotation);
			}
			bWet=false;bDive=false;Tint(false);
			for (auto& Pair:Cells) Pair.Value.Clear();
			Cells.Reset();Active=FIntPoint(MAX_int32,MAX_int32);LastDepth=-1;
			if (Pawn.IsValid() && Pawn->GetCharacterMovement()->MovementMode==MOVE_Custom)
				Pawn->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
		}
		void Sound(const TCHAR* Name,float Volume)
		{
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Ocean/S_%s.S_%s"),Name,Name);
			if (auto* Wave=LoadObject<USoundBase>(nullptr,*Path))
				UGameplayStatics::PlaySound2D(Pawn.Get(),Wave,Volume,FMath::FRandRange(.89f,1.1f));
		}
		UStaticMeshComponent* Piece(const TCHAR* Kind,const FVector& Pos,bool bSolid=false,float Yaw=0)
		{
			const FString Path=FString::Printf(TEXT("/Game/ViceVersa/Ocean/SM_%s.SM_%s"),Kind,Kind);
			UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*Path);
			if (!Mesh || !Reef.IsValid()) return nullptr;
			auto* Part=NewObject<UStaticMeshComponent>(Reef.Get(),NAME_None,RF_Transient);
			Part->SetMobility(EComponentMobility::Movable);
			Part->SetStaticMesh(Mesh);
			Part->SetCastShadow(false);
			Part->SetGenerateOverlapEvents(false);
			Part->SetCanEverAffectNavigation(false);
			Part->SetCollisionEnabled(bSolid?ECollisionEnabled::QueryOnly:ECollisionEnabled::NoCollision);
			if (bSolid)
			{
				Part->SetCollisionObjectType(ECC_WorldStatic);
				Part->SetCollisionResponseToAllChannels(ECR_Ignore);
				Part->SetCollisionResponseToChannel(ECC_Pawn,ECR_Block);
				Part->SetCollisionResponseToChannel(ECC_Camera,ECR_Block);
			}
			Part->SetWorldLocationAndRotation(Pos,FRotator(0,Yaw,0));
			Part->RegisterComponent();
			return Part;
		}
		// Sample level geometry at shared corners. A distance field in whole grid
		// steps guarantees that a tile spans at most two adjacent depth levels.
		TMap<FIntPoint,bool> Land;
		TMap<FIntPoint,int32> Shelf;
		bool HasLand(FIntPoint K)
		{
			if (const bool* Found=Land.Find(K)) return *Found;
			const FVector P=Center(K)-FVector(1800,1800,0);
			FCollisionQueryParams Query(SCENE_QUERY_STAT(VVCoast),true,Pawn.Get());
			Query.AddIgnoredActor(Reef.Get());
			const bool Solid=Pawn->GetWorld()->LineTraceTestByChannel(P+FVector(0,0,9100),P-FVector(0,0,63),ECC_Visibility,Query);
			Land.Add(K,Solid);
			return Solid;
		}
		int32 Sounding(FIntPoint K)
		{
			if (const int32* Row=Shelf.Find(K)) return *Row;
			const int32 Offshore=12+FMath::FloorToInt(1.65*(2.+FMath::Sin(K.X*.126)+FMath::Cos(K.Y*.148)));
			const int32 Nursery=FMath::Max(FMath::Max(-2-K.X,K.X-3),FMath::Max(-1-K.Y,K.Y-1));
			int32 Level=FMath::Clamp(Nursery,0,Offshore);
			// The 35 m Jose Cuervo mesh needs a shallow bed beneath the entire
			// skirt. Cap the shared corner field, preserving one-step slopes.
			const int32 ReefRange=FMath::Max(FMath::Max(6616-K.X,K.X-6619),FMath::Max(6808-K.Y,K.Y-6811));
			Level=FMath::Min(Level,FMath::Max(0,ReefRange));
			for (int32 Ring=0; Ring<Level+2 && Level>0; ++Ring)
			{
				for (int32 I=-Ring;I<=Ring;++I)
				{
					if (HasLand(K+FIntPoint(I,Ring)) || HasLand(K+FIntPoint(I,-Ring)) ||
						HasLand(K+FIntPoint(Ring,I)) || HasLand(K+FIntPoint(-Ring,I)))
					{
						Level=FMath::Max(0,Ring-2);
						break;
					}
				}
			}
			return Shelf.Add(K,Level);
		}
		static double FloorZ(int32 Level)
		{
			constexpr int32 Depths[]={1460,2310,3510,5130,7140,9520,12180,15080,18150,21200,24350,
				27500,30600,33700,36700,39500,41900,44100,46000};
			return -double(Depths[FMath::Clamp(Level,0,18)]);
		}
		static double Bed(const FSeaCell& Cell,FVector Delta)
		{
			if (Cell.Kind==14) return Delta.Size2D()<1050. ? -10080. : -1460.;
			const double X=FMath::Clamp(.5+Delta.X/Tile,0.,1.);
			const double Y=FMath::Clamp(.5+Delta.Y/Tile,0.,1.);
			return FMath::Lerp(FMath::Lerp(Cell.Floor[0],Cell.Floor[1],X),FMath::Lerp(Cell.Floor[2],Cell.Floor[3],X),Y);
		}
		void School(FSeaCell& Cell,FVector C,const TCHAR* Kind,int32 N,double Depth,float Scale,float Seed,bool Large=false)
		{
			auto& Group=Cell.Groups.AddDefaulted_GetRef();
			Group.First=Cell.Shoal.Num();
			Group.Seed=Seed;
			Group.Level=Depth;
			Group.Scale=Scale;
			Group.bLarge=Large;
			for (int32 I=0;I<N;++I)
			{
				if (auto* Animal=Piece(Kind,C+FVector(0,0,Depth)))
				{
					Animal->SetVisibility(false);
					Cell.Shoal.Add(Animal);
					++Group.Count;
				}
			}
		}
		void Populate(FIntPoint K,FSeaCell& Cell,int32 H)
		{
			const FVector C=Center(K);
			const bool ReefHere=K==FIntPoint::ZeroValue;
			const bool ShelfHere=Cell.Kind<8;
			const bool Ruins=H==2 || H==3 || H==6 || H==7;
			const double Bottom=Bed(Cell,FVector::ZeroVector);
			FRandomStream Random(int32(GetTypeHash(K)^0x16b781a3u));
			const float Plankton=FMath::PerlinNoise2D(FVector2D(K.X*.317+.107,K.Y*.317+.88));
			const float Richness=Plankton+.60f*Random.FRand()+(H==0 || H==1?.28f:0.f);
			// There are long, genuinely empty stretches of sand and open water.
			if (!ReefHere && (K==FIntPoint(1,-1) || (Richness<.08f && !Ruins) || (!ShelfHere && Richness<.22f))) return;
			const float Seed=Random.FRand()*6.28f;
			if (ShelfHere)
			{
				const TCHAR* Fish[]={TEXT("Sergeant"),TEXT("Snapper"),TEXT("Tang"),TEXT("Silver"),TEXT("Parrot"),TEXT("Needle"),TEXT("Angel"),TEXT("Tang")};
				const TCHAR* Visitors[]={TEXT("Turtle"),TEXT("Manatee"),TEXT("Ray"),TEXT("Turtle"),TEXT("Shark"),TEXT("Ray"),TEXT("Turtle"),TEXT("Ray")};
				const int32 Count=ReefHere?33:Random.RandRange(8,Richness>.58f?40:17);
				School(Cell,C,Fish[H],Count,H==4?-1260.:-552.,H==5?.39f:.58f,ReefHere?.69f:Seed);
				if (ReefHere || Richness>.55f)
					School(Cell,C,ReefHere?TEXT("Tang"):TEXT("Silver"),Random.RandRange(11,26),H==1?-396.:-764.,.51f,Seed+2.87f);
				if (ReefHere || Random.FRand()<.54f)
					School(Cell,C,Visitors[H],1,H==1?-483.:-708.,H==1?2.25f:1.79f,Seed+4.94f,true);
				return;
			}
			if (Random.FRand()<.51f)
				School(Cell,C,TEXT("Silver"),Random.RandRange(16,42),-656.,.57f,Seed);
			if (Random.FRand()<.46f)
				School(Cell,C,Random.FRand()<.48f?TEXT("Manta"):TEXT("Shark"),1,FMath::Max(Bottom+766.,-1974.),2.42f,Seed+2.03f,true);
			// A deeper scattering layer rises at dusk and sinks again after dawn.
			if (Bottom<-5400.)
			{
				const int32 Schools=FMath::Clamp(int32(-Bottom/10400.),1,4);
				for (int32 J=0;J<Schools;++J)
				{
					const bool Small=Random.FRand()<.61f;
					const double Z=FMath::Lerp(-2480.,Bottom+1340.,(J+.45)/Schools);
					School(Cell,C,Small?TEXT("Lantern"):TEXT("Squid"),Small?Random.RandRange(17,36):Random.RandRange(4,9),
						Z,Small?.64f:1.27f,Seed+J*1.31f+2.f);
				}
			}
			if (Cell.Kind!=8 && Cell.Kind!=9 && Richness>.42f)
				School(Cell,C,TEXT("Bell"),Random.RandRange(5,11),Bottom+686.,1.54f,Seed+3.59f);
		}
		void BuildCell(FIntPoint K,FSeaCell& Cell)
		{
			int32 Levels[4],Low=18,High=0;
			for (int32 I=0;I<4;++I)
			{
				Levels[I]=Sounding(K+FIntPoint(I%2,I/2));
				Cell.Floor[I]=FloorZ(Levels[I]);
				Low=FMath::Min(Low,Levels[I]);
				High=FMath::Max(High,Levels[I]);
			}
			const FVector C=Center(K);
			const bool bReefShelf=FMath::Abs(K.X-6617)<=1 && FMath::Abs(K.Y-6809)<=1;
			const int32 H=bReefShelf?5:Habitat(K);
			const float Yaw=(FMath::Abs(K.X)<=2 && FMath::Abs(K.Y)<=1)?0.f:90.f*(GetTypeHash(K)%4);
			// A limestone shaft just beyond the home trawler, plus occasional shelf sinkholes.
			if (!bReefShelf && High==0 && (K==FIntPoint(0,-2) ||
				((FMath::Abs(K.X)>3 || FMath::Abs(K.Y)>3) && GetTypeHash(K)%59==7 && !HasLand(K))))
			{
				Cell.Kind=14;
				Cell.Scenery.Add(Piece(TEXT("BlueHole"),C,true));
				Cell.Scenery.Add(Piece(TEXT("HoleBloom"),C));
				School(Cell,C,TEXT("Silver"),31,-715.,.47f,.61f);
				School(Cell,C,TEXT("Parrot"),12,-2260.,.58f,3.73f);
				School(Cell,C,TEXT("Squid"),6,-4870.,.89f,1.37f);
				School(Cell,C,TEXT("Lantern"),29,-7230.,.64f,3.29f);
				School(Cell,C,TEXT("Bell"),9,-9370.,1.64f,2.51f);
				return;
			}
			if (High==0)
			{
				Cell.Kind=H;
				const TCHAR* Biomes[]={TEXT("Coral"),TEXT("Grass"),TEXT("Cave"),TEXT("Wreck"),TEXT("Deep"),TEXT("Sand"),TEXT("Sloop"),TEXT("Grotto")};
				const TCHAR* Landmarks[]={nullptr,nullptr,TEXT("Limestone"),TEXT("Trawler"),nullptr,nullptr,TEXT("Sloop"),TEXT("Cenote")};
				const TCHAR* Growth[]={nullptr,nullptr,TEXT("LimestoneBloom"),TEXT("TrawlerLife"),nullptr,nullptr,TEXT("SloopLife"),TEXT("CenoteBloom")};
				Cell.Scenery.Add(Piece(*FString::Printf(TEXT("Floor%s"),Biomes[H]),C,true,Yaw));
				Cell.Scenery.Add(Piece(*FString::Printf(TEXT("Garden%s"),Biomes[H]),C,false,Yaw));
				if (Landmarks[H])
				{
					Cell.Scenery.Add(Piece(Landmarks[H],C,true,Yaw));
					Cell.Scenery.Add(Piece(Growth[H],C,false,Yaw));
				}
			}
			else if (High>Low)
			{
				ensureMsgf(High==Low+1,TEXT("Discontinuous ocean slope"));
				uint32 Mask=0;
				for (int32 I=0;I<4;++I) if (Levels[I]>Low) Mask|=1u<<I;
				Cell.Kind=High<6?8:9;
				const FVector Top=C+FVector(0,0,FloorZ(Low));
				auto* Slope=Piece(*FString::Printf(TEXT("Shelf%02u"),Mask),Top,true);
				if (Slope) Slope->SetWorldScale3D(FVector(1.,1.,(FloorZ(Low)-FloorZ(High))*.001));
				Cell.Scenery.Add(Slope);
			}
			else
			{
				const FVector Floor=C+FVector(0,0,FloorZ(Low));
				const int32 Roll=GetTypeHash(K)%17;
				Cell.Kind=Roll<=2?11:(Roll==3?12:(Roll==4?13:10));
				Cell.Scenery.Add(Piece(TEXT("Basin"),Floor,true,Yaw));
				if (Cell.Kind==11) Cell.Scenery.Add(Piece(TEXT("ChimneyWall"),Floor,true,Yaw));
				else if (Cell.Kind==12) Cell.Scenery.Add(Piece(TEXT("WhaleFall"),Floor,false,Yaw));
				else if (Cell.Kind==13) Cell.Scenery.Add(Piece(TEXT("Seep"),Floor,false,Yaw));
				else if (Roll%2) Cell.Scenery.Add(Piece(TEXT("Scree"),Floor,false,Yaw));
			}
			// The mapped reef has a separate school in the World Partition cell.
			if (K!=FIntPoint(6617,6809)) Populate(K,Cell,H);
		}
		void Stream(FVector Pos)
		{
			const FIntPoint K=Address(Pos);
			if (K==Active) return;
			Active=K;LastDepth=-1;
			if (Land.Num()>8192) Land.Reset();
			if (Shelf.Num()>2048) Shelf.Reset();
			for (auto It=Cells.CreateIterator();It;++It)
			{
				const auto D=It.Key()-K;
				if (FMath::Max(FMath::Abs(D.X),FMath::Abs(D.Y))>1) {It.Value().Clear();It.RemoveCurrent();}
			}
			// Always build the floor under the pawn first. The outer edge is beyond visibility.
			if (!Cells.Contains(K)) BuildCell(K,Cells.Add(K));
			for (int32 X=-1;X<=1;++X) for (int32 Y=-1;Y<=1;++Y)
			{
				FIntPoint Key=K+FIntPoint(X,Y);
				if (!Cells.Contains(Key)) BuildCell(Key,Cells.Add(Key));
			}
			const FSeaCell& Local=Cells.FindChecked(K);
			UE_LOG(LogTemp,Display,TEXT("VV Ocean: %s [%d,%d] procedural base %.1f m, %d schools, %d animals, %d cells"),
				Title(Local.Kind),K.X,K.Y,(Line-Bed(Local,FVector::ZeroVector))*.01,Local.Groups.Num(),Local.Shoal.Num(),Cells.Num());
		}
		void Wildlife(const FVector& Pos)
		{
			if (Age<NextPose) return;
			const float StepTime=FMath::Clamp(Age-NextPose+.085f,.03f,.19f);
			NextPose=Age+.085f;
			const double T=FMath::FloorToDouble(Pawn->GetWorld()->GetTimeSeconds()*10.)*.1;
			const auto* Session=RetailSessions().Find(Pawn.Get());
			const double Hour=Session && Session->Clock.IsValid()?Session->Clock->GetTimeOfDay():12.;
			const double Night=1.-FMath::SmoothStep(5.3,7.4,Hour)+FMath::SmoothStep(17.7,20.9,Hour);
			const FVector Right=Camera->GetRightVector();
			const FQuat Card=FRotationMatrix::MakeFromXY(Right,-Camera->GetForwardVector()).ToQuat();
			const FVector Eye=Camera->GetComponentLocation();
			for (auto& Pair:Cells)
			{
				auto& Cell=Pair.Value;
				const FVector Base=Center(Pair.Key);
				const int32 H=Cell.Kind;
				const bool Ruins=H==2 || H==3 || H==6 || H==7 || H==11;
				for (auto& G:Cell.Groups)
				{
					const bool Rising=G.Level<-2550. && G.Count>=16;
					const bool Jelly=G.Scale>1.5f && !G.bLarge;
					const double Z=G.Level+(Rising ? Night*FMath::Min(H==14?1850.:5200.,-G.Level*.46) : 0.);
					// Skip entire schools outside the visible depth layer.
					if (!bLens || FMath::Abs(Z-Eye.Z)>5300. || FVector::DistSquared2D(Base,Eye)>FMath::Square(6380.))
					{
						if (G.bVisible)
							for (int32 I=0;I<G.Count;++I) if (auto* A=Cell.Shoal[G.First+I].Get()) A->SetVisibility(false);
						G.bVisible=false;
						continue;
					}
					G.bVisible=true;
					const double Rate=(Jelly?.036:(G.bLarge?.091:.155))*(1.+.19*FMath::Sin(G.Seed*2.));
					const double A=T*Rate+G.Seed+.27*FMath::Sin(T*.19+G.Seed);
					const double Radius=(H==14 && Z<-1140.)?423.:(Ruins?1404.:(G.bLarge?1130.:781.+183.*FMath::Sin(T*.19+G.Seed)));
					const FVector Direction(-FMath::Sin(A),FMath::Cos(A),0.);
					const FVector Lateral(Direction.Y,-Direction.X,0.);
					const FVector CenterNow=Base+Lateral*Radius+FVector(0,0,Z+76.*FMath::Sin(A*2.11));
					const FVector Danger=CenterNow-Pos;
					const double Flee=FMath::Clamp((721.-Danger.Size())/445.,0.,1.);
					const FVector Escape=Danger.GetSafeNormal()*Flee*(190.+.39*Speed.Size());
					G.Avoid=FMath::VInterpTo(G.Avoid,Escape,StepTime,Flee>.01?4.7f:1.28f);
					const double Turn=Direction.Dot(Right);
					const double Face=Turn<0?-1.:1.;
					for (int32 I=0;I<G.Count;++I)
					{
						auto* Part=Cell.Shoal[G.First+I].Get();
						if (!Part) continue;
						const double Wave=G.Seed+I*2.39996;
						const double Spread=G.bLarge?0.:FMath::Sqrt((I+1.)/G.Count)*(1.+.57*Flee);
						const double Beat=FMath::Sin(T*(G.bLarge?2.76:7.91)+Wave);
						const double Breathing=1.+.16*FMath::Sin(T*.82+Wave*.039);
						const double L=Spread*FMath::Sin(Wave)*334.*Breathing;
						const double W=Spread*FMath::Cos(Wave)*211.;
						const double Rise=Spread*(125.*FMath::Sin(Wave*1.61)+27.*FMath::Sin(T*1.34+I));
						FVector P=CenterNow+G.Avoid+Direction*(L+14.*Beat)+Lateral*W+FVector(0,0,Rise);
						const FVector Near=P-Pos;
						if (Near.SizeSquared()<FMath::Square(270.))
							P+=Near.GetSafeNormal()*(270.-Near.Size())*.81;
						if (H==14 && Z<-1330.)
						{
							const FVector Local=P-Base;
							P=Base+Local.GetClampedToMaxSize2D(628.);
						}
						if (H>=8) P.Z=FMath::Max(P.Z,Bed(Cell,P-Base)+348.);
						if (Jelly) P.Z+=62.*FMath::Sin(T*1.57+Wave);
						P.Z=FMath::Min(P.Z,Line-86.);
						const double Dist=FVector::Distance(Eye,P);
						const bool Show=Dist<4160. && Dist>76. && (H!=1 || P.Z>-805.);
						if (Part->IsVisible()!=Show) Part->SetVisibility(Show);
						if (!Show) continue;
						const double Size=G.Scale*(1.+.12*FMath::Sin(Wave*6.))*(1.-FMath::SmoothStep(3520.,4160.,Dist));
						const double Width=Jelly?(1.+.09*FMath::Sin(T*3.+Wave)):(.46+.54*FMath::Abs(Turn))*(1.+Beat*.078);
						const FQuat Flex=FQuat(FVector::YAxisVector,Beat*(G.bLarge?.107:.075)+.12*FMath::Sin(A*3.)+.24*Flee*FMath::Sin(Wave));
						Part->SetWorldTransform(FTransform(Card*Flex,P,FVector((Jelly?1.:Face)*Size*Width,Size,Size*(Jelly?2.-Width:1.))));
					}
				}
			}
		}
		void Drop(int32 Style,FVector Origin,FVector V,float Life)
		{
			if (Spray.Num()>66) return;
			auto* Art=Piece(Style==0?TEXT("Wake"):(Style==1?TEXT("Splash"):TEXT("Bubble")),Origin);
			if (Art) Spray.Add({Art,Origin,V,0.f,Life,Style});
		}
		void Burst(FVector Pos,float Force)
		{
			Pos.Z=Line+28;
			Drop(0,Pos,FVector::ZeroVector,1.04f);
			for (int32 I=0;I<19;++I)
			{
				const double A=I*2.4;
				const FVector V(FMath::Cos(A),FMath::Sin(A),0.);
				Drop(1,Pos+V*30,(V*FMath::FRandRange(74.0f,264.0f)+FVector(0,0,FMath::FRandRange(154.0f,485.0f)))*Force,.88f);
			}
			Sound(TEXT("Splash"),.85f);
		}
		void Fx(float Delta)
		{
			for (int32 I=Spray.Num()-1;I>=0;--I)
			{
				FSeaDrop& D=Spray[I];
				D.Age+=Delta;
				auto* Art=D.Art.Get();
				const double A=D.Age/D.Duration;
				FVector P=D.Point+D.Speed*D.Age;
				double Scale=1.-A*.81;
				FQuat Rot=FQuat::Identity;
				if (D.Style==0) Scale=.42+1.45*A;
				if (D.Style==1)
				{
					P.Z-=535.*D.Age*D.Age;
					Rot=FRotationMatrix::MakeFromZ(D.Speed-FVector(0,0,1070.*D.Age)).ToQuat();
				}
				if (D.Style==2)
				{
					P.Y+=FMath::Sin(D.Age*6.)*12;
					Rot=FRotationMatrix::MakeFromZ(Camera->GetForwardVector()).ToQuat();
					Scale=.42+A*.88;
				}
				if (!Art || A>=1. || (D.Style==1 && P.Z<Line) || (D.Style==2 && P.Z>=Line))
				{
					if (Art) Art->DestroyComponent();
					Spray.RemoveAtSwap(I);
					continue;
				}
				Art->SetWorldTransform(FTransform(Rot,P,FVector(Scale)));
			}
		}
		void Instrument(FVector Location)
		{
			if (!Port.IsValid()) return;
			if (!Readout.IsValid())
			{
				TWeakObjectPtr<AViceVersaPlayerCharacter> Weak=Pawn;
				Readout=SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
					.Visibility_Lambda([Weak](){return Weak.IsValid() && !UGameplayStatics::IsGamePaused(Weak.Get())?EVisibility::HitTestInvisible:EVisibility::Collapsed;})
					.Padding(24).HAlign(HAlign_Left).VAlign(VAlign_Bottom)
					[
						SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(.007f,.038f,.062f,.87f))
						.Padding(FMargin(15,8))[ SAssignNew(Gauge,STextBlock).Font(FCoreStyle::GetDefaultFontStyle("Bold",13)).ColorAndOpacity(FLinearColor(.91f,.95f,.74f)) ]
					];
				Port->AddViewportWidgetContent(Readout.ToSharedRef(),4);
			}
			const int32 D=FMath::Max(0,FMath::RoundToInt((Line-Location.Z-40.)*.1));
			// Miami-Dade lists the reef at 20 ft. Only report that sounding on
			// the inscribed disk of the 26-sided platform in marine.py.
			const FVector2D ReefDelta(Location.X-23821356.84,Location.Y-24505106.44);
			const bool bOnReef=ReefDelta.SizeSquared()<=1072.*1072.;
			const int32 Reading=2*D+(bOnReef?1:0);
			if (Reading==LastDepth) return;
			LastDepth=Reading;
			const auto& Here=Cells.FindChecked(Active);
			const double Bottom=bOnReef?6.096:(Line-Bed(Here,Location-Center(Active)))*.01;
			FString Depth;
			if (bOnReef) Depth=FString::Printf(TEXT("     /     Floor ~%.1f m"),Bottom);
			else if (Here.Kind>=8 && (Here.Kind!=14 || Bottom>50.)) Depth=FString::Printf(TEXT("     /     Floor ~%.0f m"),Bottom);
			const TCHAR* Site=bOnReef?TEXT("Jos\u00e9 Cuervo Reef"):Title(Here.Kind);
			Gauge->SetText(FText::FromString(FString::Printf(TEXT("%s    /    %.1f m%s\nC or B   Dive      Space or A   Rise      Shift or RT   Fast"),Site,D*.1,*Depth)));
		}
		bool Ground(FVector P,FHitResult& Hit) const
		{
			FCollisionQueryParams Probe(SCENE_QUERY_STAT(VVSwimShore),true,Pawn.Get());
			Probe.AddIgnoredActor(Reef.Get());
			P.Z=119;
			return Pawn->GetWorld()->LineTraceSingleByChannel(Hit,P,P-FVector(0,0,185),ECC_Visibility,Probe)
				&& Hit.ImpactNormal.Z>.54;
		}
		bool Beach(FVector P,FVector Aim)
		{
			if (Aim.IsNearlyZero()) return false;
			FHitResult Shore;
			if (!Ground(P+Aim*71.,Shore)) return false;
			FHitResult Top;
			if (P.Z<Line-113. || !Ground(P+Aim*133.,Top)) return false;
			const FVector Stand=Top.ImpactPoint+FVector(0,0,Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+3.);
			FCollisionQueryParams Check(SCENE_QUERY_STAT(VVSwimExit),false,Pawn.Get());
			if (Pawn->GetWorld()->OverlapBlockingTestByChannel(Stand,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(42,87),Check)) return false;
			// Test the headroom before lifting over the abrupt cutout shore edge.
			if (Pawn->GetWorld()->SweepTestByChannel(FVector(P.X,P.Y,Stand.Z+12),Stand,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(38,80),Check)) return false;
			Pawn->SetActorLocation(Stand,false,nullptr,ETeleportType::TeleportPhysics);
			Stop();
			Pawn->GetCharacterMovement()->StopMovementImmediately();
			Pawn->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
			UE_LOG(LogTemp,Display,TEXT("VV Ocean: back on shore"));
			return true;
		}
		void Step(float Delta,float Forward,float Side)
		{
			if (Water.IsEmpty() || !Reef.IsValid() || !Pawn.IsValid() || !Camera.IsValid() || !Boom.IsValid()) return;
			auto* P=Pawn.Get();
			auto* PC=Cast<APlayerController>(P->GetController());
			if (!PC) return;
			if (!Spray.IsEmpty()) Fx(Delta);
			const FVector At=P->GetActorLocation();
			auto* Move=P->GetCharacterMovement();
			if (P->IsDriving() || At.Z>Line+120. || (bWet && Move->MovementMode!=MOVE_Custom))
			{
				if (bWet) Stop();
				return;
			}
			if (!bWet)
			{
				if (At.Z>Line+98.) return;
				bool Inside=false;
				for (auto& Sea:Water)
				{
					if (Sea.IsValid() && Sea->GetComponentsBoundingBox(true).IsInsideXY(At)) {Inside=true;break;}
				}
				if (!Inside) return;
				if (auto* Phone=RetailSessions().Find(P);Phone && Phone->bInView) StowPhone(P,*Phone);
				bWet=true;bDive=At.Z<Line-127.;
				const float Impact=FMath::Abs(Move->Velocity.Z);
				Speed=Move->Velocity.GetClampedToMaxSize2D(344.);
				Speed.Z=bDive?0.:-FMath::Min(312.f,Impact*.52f);
				OldLength=Boom->TargetArmLength;OldSocket=Boom->SocketOffset;
				OldBoomRotation=Boom->GetRelativeRotation();
				bOldInheritPitch=Boom->bInheritPitch;
				Boom->bInheritPitch=false;
				P->StopJumping();
				Move->SetMovementMode(MOVE_Custom,64);
				if (!bDive) Burst(At,FMath::Clamp(.69f+Impact/1200.f,.75f,1.4f));
				Stroke=.32f;Breath=.33f;
			}
			Age+=Delta;Stroke-=Delta;Breath-=Delta;
			Stream(At);
			const bool bInput=!WheelUp(P);
			const bool Down=bInput && (PC->IsInputKeyDown(EKeys::C)||PC->IsInputKeyDown(EKeys::LeftControl)||PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Right));
			const bool Up=bInput && (PC->IsInputKeyDown(EKeys::SpaceBar)||PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom));
			const bool Fast=PC->IsInputKeyDown(EKeys::LeftShift)||PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis)>.38;
			const float Cruise=Fast ? (bDive?710.f:496.f) : (bDive?354.f:295.f);
			if (Down && !bDive) {bDive=true;Burst(At,.62f);Breath=.06f;}
			const FRotator Look=PC->GetControlRotation();
			const FRotationMatrix Axes(FRotator(0,Look.Yaw,0));
			FVector2D Stick(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX),PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY));
			if (Stick.SizeSquared()<.0225) Stick=FVector2D::ZeroVector;
			const FVector Fwd=Axes.GetUnitAxis(EAxis::X),Right=Axes.GetUnitAxis(EAxis::Y);
			FVector Desired=(Fwd*(Forward+Stick.Y)+Right*(Side+Stick.X)).GetClampedToMaxSize(1.);
			if (!bInput) Desired=FVector::ZeroVector;
			const FVector Aim=Desired.GetSafeNormal2D();
			if (Beach(At,Aim)) {Burst(At,.48f);return;}
			if (bDive)
			{
				const double Pitch=bInput && !Down && !Up ? Look.Vector().Z*Desired.Dot(Fwd)*.94:0.;
				Desired.Z=Down?-1.:(Up?1.:Pitch);
				Desired=Desired.GetClampedToMaxSize(1.);
			}
			FVector Target=Desired*Cruise;
			if (!bDive) Target.Z=FMath::Clamp((Line-34.+4.*FMath::Sin(Age*3.1)-At.Z)*6.,-320.,151.);
			Speed=FMath::VInterpTo(Speed,Target,Delta,bDive?5.7f:8.5f);
			if (bDive && !Down && At.Z>Line-68. && Speed.Z>20.)
			{
				bDive=false;Speed.Z=74.;Burst(At,.82f);
			}
			FVector Offset=Speed*FMath::Min(Delta,.083f);
			// Mesh collision determines the swimming floor. Guard against deep voids if a mesh fails to stream.
			Offset.Z=FMath::Max(Offset.Z,FloorZ(18)-450.-At.Z);
			if (bDive && !Down && At.Z<Line-66.) Offset.Z=FMath::Min(Offset.Z,Line-59.-At.Z);
			FHitResult Roof;
			if (At.Z<Line-98. && !Aim.IsNearlyZero() && Ground(At+Offset+Aim*49.,Roof))
			{
				Offset.X=0;Offset.Y=0;Speed.X=0;Speed.Y=0;
			}
			FHitResult Collision;
			P->AddActorWorldOffset(Offset,true,&Collision);
			if (Collision.IsValidBlockingHit())
			{
				Speed=FVector::VectorPlaneProject(Speed,Collision.Normal);
				P->AddActorWorldOffset(FVector::VectorPlaneProject(Offset,Collision.Normal)*(1.-Collision.Time),true);
			}
			Move->Velocity=Speed;
			Move->UpdateComponentVelocity();
			const FVector Now=P->GetActorLocation();
			const bool Below=Now.Z<Line-90.;
			Boom->TargetArmLength=FMath::FInterpTo(Boom->TargetArmLength,Below?415.f:405.f,Delta,5.f);
			Boom->SocketOffset=FMath::VInterpTo(Boom->SocketOffset,Below?FVector(0,59,34):FVector(0,39,122),Delta,6.f);
			// Both ocean surfaces are 100 cm thick. Orbit on the swimmer's side
			// of the slab while keeping the full control pitch for dive steering.
			const bool Submerged=Now.Z<Line-135.;
			const double Lift=Boom->SocketOffset.Z;
			const double Arm=Boom->TargetArmLength;
			const double Radius=FMath::Max(1.,FMath::Sqrt(Arm*Arm+Lift*Lift));
			const double Height=Line+(Submerged?-142.:36.)-Now.Z;
			const double Limit=FMath::RadiansToDegrees(FMath::Atan2(Lift,Arm)-FMath::Asin(FMath::Clamp(Height/Radius,-1.,1.)));
			FRotator Orbit=OldBoomRotation;
			const double Pitch=FRotator::NormalizeAxis(Look.Pitch);
			Orbit.Pitch=Submerged ? (Height>=Radius ? Pitch : FMath::Max(Pitch,Limit)) : FMath::Min(Pitch,Limit);
			Boom->SetRelativeRotation(Orbit);
			Tint(Camera->GetComponentLocation().Z<Line-6.);
			const float Cycle=FMath::FloorToFloat(Age*9.f)/9.f;
			const float Lean=Below ? -1.02f*float(Desired.Dot(Right))-.61f*float(Desired.Dot(Fwd))+(Down?1.35f:0.f) : -.23f*float(Desired.Dot(Right));
			Pose=FMath::FInterpTo(Pose,Lean+.089f*FMath::Sin(Cycle*(Fast?8:5)),Delta,6.f);
			if (Stroke<=0 && !Below && Speed.Size2D()>75.)
			{
				FVector Surface(Now.X,Now.Y,Line+27.);
				Drop(0,Surface,-Speed*.12,.83f);
				for (int32 I=0;I<5;++I) Drop(1,Surface+Right*(I%2?38.:-38.),Right*(I%2?107.:-107.)+FVector(0,0,FMath::RandRange(88,202)),.51f);
				Sound(TEXT("Stroke"),.48f);Stroke=Fast?.39f:.68f;
			}
			if (Below && Breath<=0)
			{
				for (int32 I=0;I<6;++I)
					Drop(2,Now+FVector(0,0,52),FVector(FMath::RandRange(-37,37),FMath::RandRange(-40,40),FMath::RandRange(108,202)),1.81f);
				Sound(TEXT("Exhale"),.43f);Breath=Fast?1.35f:2.47f;
			}
			Wildlife(Now);Instrument(Now);
		}
	};
	TMap<TWeakObjectPtr<AViceVersaPlayerCharacter>,FPaperSea> PaperSeas;
	bool InSea(AViceVersaPlayerCharacter* P)
	{
		const FPaperSea* S=PaperSeas.Find(P);
		return S && S->bWet;
	}

	// Airport outlets are authored meshes. Their tags identify the menu and the
	// matching pickup prop. The wallet and its save transaction stay authoritative.
	struct FTerminalOrder
	{
		TArray<TWeakObjectPtr<AActor>> Outlets;
		TMap<FName,TWeakObjectPtr<AActor>> Trays;
		TWeakObjectPtr<AActor> Near;
		TWeakObjectPtr<AActor> Serving;
		TWeakObjectPtr<UGameViewportClient> Port;
		TSharedPtr<SWidget> Panel;
		TSharedPtr<STextBlock> Text;
		FString Last, Receipt;
		// Standard snack service plus any food and beverages bought in this session.
		TArray<FString> Meals{TEXT("Snack box")},Drinks{TEXT("Water")};
		int32 Choice = 0;
		bool bMenu = false;
		double Until = 0;
		FVector Tray = FVector::ZeroVector;

		void Bind(AViceVersaPlayerCharacter* Player)
		{
			Port=Player->GetWorld()->GetGameViewport();
			for (TActorIterator<AStaticMeshActor> It(Player->GetWorld()); It; ++It)
			{
				if (It->Tags.Num()<4) continue;
				if (It->ActorHasTag(TEXT("VV_Outlet")) || It->ActorHasTag(TEXT("VV_Staff"))) Outlets.Add(*It);
				else if (It->ActorHasTag(TEXT("VV_ClaimBag")))
				{
					Trays.Add(It->Tags[1],*It);
					It->SetActorHiddenInGame(true);
				}
				else if (It->ActorHasTag(TEXT("VV_Tray")))
				{
					Trays.Add(It->Tags[1],*It);
					It->SetActorHiddenInGame(true);
				}
			}
		}

		void Clear()
		{
			if (Serving.IsValid())
			{
				Serving->SetActorHiddenInGame(true);
				Serving->SetActorLocation(Tray);
			}
			Serving.Reset();
			if (Port.IsValid() && Panel) Port->RemoveViewportWidgetContent(Panel.ToSharedRef());
			Text.Reset(); Panel.Reset(); Near.Reset();
			bMenu=false; Choice=0; Until=0; Last.Reset();
		}

		AActor* Find(AViceVersaPlayerCharacter* Player)
		{
			const auto* Wallet=RetailSessions().Find(Player);
			if (!Wallet || Wallet->bInView || Wallet->bRaised || Player->IsDriving() ||
				WheelUp(Player) || InSea(Player) || UGameplayStatics::IsGamePaused(Player)) return nullptr;
			AActor* Closest=nullptr;
			double Best=245.*245.;
			for (const auto& Weak:Outlets)
			{
				AActor* Stand=Weak.Get();
				if (!Stand) continue;
				const FVector To=Stand->GetActorLocation()-Player->GetActorLocation();
				if (FMath::Abs(To.Z)>145. || To.SizeSquared2D()>=Best ||
					FVector::DotProduct(To,Stand->GetActorRightVector())<24.) continue;
				Best=To.SizeSquared2D();
				Closest=Stand;
			}
			return Closest;
		}

		void Step(AViceVersaPlayerCharacter* Player,FKey Key = EKeys::Invalid)
		{
			AActor* Stand=Find(Player);
			if (Stand!=Near.Get() || (!Stand && Panel)) Clear();
			if (!Stand || !Port.IsValid()) return;
			Near=Stand;
			auto& Wallet=RetailSessions().FindChecked(Player);
			const double Time=Player->GetWorld()->GetTimeSeconds();
			const bool bAction=Key==EKeys::E || Key==EKeys::Gamepad_FaceButton_Left;
			if (Time>=Until)
			{
				if (Serving.IsValid())
				{
					Serving->SetActorHiddenInGame(true);
					Serving->SetActorLocation(Tray);
					Serving.Reset();
				}
				if (Key==EKeys::Gamepad_FaceButton_Right || Key==EKeys::RightMouseButton) bMenu=false;
				if (bMenu)
				{
					if (Key==EKeys::Left || Key==EKeys::Gamepad_DPad_Left) Choice=(Choice+2)%3;
					if (Key==EKeys::Right || Key==EKeys::Gamepad_DPad_Right) Choice=(Choice+1)%3;
				}
			}
			// Service desks use the same three choices as outlets, with a reply or destination in place of a price.
			if (Stand->Tags.Num()<7) return;
			FString Product,Price;
			if (!Stand->Tags[4+Choice].ToString().Split(TEXT("|"),&Product,&Price)) return;
			const int32 Cost=FCString::Atoi(*Price);
			const bool bStaff=Stand->ActorHasTag(TEXT("VV_Staff"));
			if (!bStaff && Cost<=0) return;
			const FString Title=Stand->Tags[3].ToString();
			AActor* Bag=Trays.FindRef(FName(TEXT("ClaimSuitcase"))).Get();
			const bool bClaim=bStaff && Stand->ActorHasTag(TEXT("VV_Baggage")) && Choice==0;
			if (bClaim && Bag && Bag->GetAttachParentActor()==Player) Product=TEXT("Return my bag");
			if (bAction && Time>=Until)
			{
				if (!bMenu) bMenu=true;
				else if (bStaff)
				{
					bMenu=false;
					Receipt=Price;
					Until=Time+3.5;
					if (bClaim)
					{
						Receipt=TEXT("Your bag is not available yet.");
						if (Bag && Bag->GetAttachParentActor()==Player)
						{
							Bag->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
							Bag->SetActorHiddenInGame(true);
							Receipt=TEXT("Your bag is back at baggage service.");
						}
						else if (Bag && !Bag->GetAttachParentActor() &&
							Bag->AttachToActor(Player,FAttachmentTransformRules::SnapToTargetNotIncludingScale))
						{
							Bag->SetActorRelativeLocation(FVector(-25.,58.,6.-Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
							Bag->SetActorHiddenInGame(false);
							Receipt=TEXT("Bag collected. Return it at any baggage desk.");
						}
					}
					else if (Stand->ActorHasTag(TEXT("VV_Travel")))
					{
						for (const auto& Weak : Outlets)
						{
							AActor* Stop=Weak.Get();
							if (!Stop || !Stop->ActorHasTag(TEXT("VV_Staff")) || Stop->Tags[1]!=FName(*Price)) continue;
							const FVector Landing=Stop->GetActorLocation()-Stop->GetActorRightVector()*165.
								+FVector(0.,0.,Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+5.);
							if (Player->TeleportTo(Landing,Player->GetActorRotation()))
							{
								Player->GetCharacterMovement()->StopMovementImmediately();
								UE_LOG(LogTemp,Display,TEXT("TPA arrived at %s"),*Product);
								Clear();
								return;
							}
							Receipt=TEXT("The landing is occupied. Try again in a moment.");
							break;
						}
					}
					UE_LOG(LogTemp,Display,TEXT("TPA service %s / %s"),*Title,*Receipt);
				}
				else
				{
					Until=Time+2.15;
					bMenu=false;
					FPhonePrefs Next=Wallet.Prefs;
					if (Next.Cash<Cost) Receipt=TEXT("Not enough cash");
					else
					{
						Next.Cash-=Cost;
						if (!CommitPrefs(Wallet,Next)) Receipt=TEXT("Could not save. No charge.");
						else
						{
							Receipt=FString::Printf(TEXT("%s   -$%d    /    $%d left"),*Product,Cost,Next.Cash);
							const bool Beverage=Title==TEXT("ICE COLD") || Title==TEXT("BEAN JET") || Product==TEXT("Cuban coffee");
							(Beverage ? Drinks : Meals).Add(Product);
							Serving=Trays.FindRef(Stand->Tags[1]);
							if (Serving.IsValid())
							{
								Tray=Serving->GetActorLocation();
								Serving->SetActorHiddenInGame(false);
							}
							PlayCue(Wallet,TEXT("Text"),true);
							UE_LOG(LogTemp,Display,TEXT("Bay Palm purchase %s at %s for $%d"),*Product,*Title,Cost);
						}
					}
				}
			}
			if (Serving.IsValid())
			{
				const double T=FMath::Clamp((Time-Until+2.15)*.55,0.,1.);
				const double Beat=FMath::FloorToDouble(T*14.)/14.;
				const FVector Target=Player->GetActorLocation()+FVector(0.,0.,37.);
				Serving->SetActorLocation(FMath::Lerp(Tray,Target,Beat)+FVector(0.,0.,35.*FMath::Sin(Beat*PI)));
			}
			FString Line;
			if (Time<Until) Line=Receipt;
			else if (bStaff && !bMenu && Stand->ActorHasTag(TEXT("VV_Computer")))
				Line=Title+TEXT("     /     E or X   Talk     /     Aim at screen for flights");
			else if (bStaff && !bMenu) Line=FString::Printf(TEXT("%s     /     E or X   %s"),*Title,
				Stand->ActorHasTag(TEXT("VV_Travel")) ? TEXT("Destinations") : TEXT("Talk"));
			else if (bStaff) Line=FString::Printf(TEXT("%s\n<   %s   >      %d/3\nLeft / Right    E or X  Select    RMB or B  Back"),*Title,*Product,Choice+1);
			else if (!bMenu) Line=FString::Printf(TEXT("%s     /     E or X   Order"),*Title);
			else Line=FString::Printf(TEXT("%s    /    Cash $%d\n<   %s    $%d   >       %d/3\nLeft / Right    E or X  Buy    RMB or B  Back"),*Title,Wallet.Prefs.Cash,*Product,Cost,Choice+1);
			if (Last==Line) return;
			Last=Line;
			if (!Panel)
			{
				Panel=SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBrush"))
					.Visibility(EVisibility::HitTestInvisible).HAlign(HAlign_Center).VAlign(VAlign_Bottom).Padding(FMargin(0,0,0,34))
					[
						SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(.97f,.54f,.052f))
						.Padding(FMargin(3,3,3,6))
						[
							SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush")).BorderBackgroundColor(FLinearColor(.009f,.038f,.079f))
							.Padding(FMargin(22,11))
							[ SAssignNew(Text,STextBlock).Font(FCoreStyle::GetDefaultFontStyle("Bold",15)).Justification(ETextJustify::Center).ColorAndOpacity(FLinearColor(1.f,.94f,.76f)) ]
						]
					];
				Port->AddViewportWidgetContent(Panel.ToSharedRef(),5);
			}
			Text->SetText(FText::FromString(Line));
		}
	};

	TMap<TWeakObjectPtr<AViceVersaPlayerCharacter>,FTerminalOrder> AirportOrders;

	// Baked airport-local tracks belong to the level. Both the timetable and
	// passenger movement sample this same clock, including under time dilation.
	// Each window shares the same folded paper mesh. Move only the panels being pulled.
	struct FPaperCovers
	{
		struct FPanel
		{
			FVector Center;
			double Yaw,HalfWidth;
			float Open=1.f,Target=1.f;
		};
		TWeakObjectPtr<UInstancedStaticMeshComponent> Pieces;
		TArray<FPanel> Panels;
		TArray<int32> Moving;
		bool Hotel=false;

		void Place(int32 Id,bool Create)
		{
			const auto& P=Panels[Id];
			auto Piece=[&](int32 Index,const FTransform& T)
			{
				if (Create) Pieces->AddInstance(T);
				else Pieces->UpdateInstanceTransform(Index,T,false,true,true);
			};
			if (!Hotel)
			{
				const double Length=1.-.916*P.Open;
				Piece(Id,FTransform(FQuat::Identity,P.Center,FVector(1,1,Length)));
				return;
			}
			const double Span=P.HalfWidth*(1.-.906*P.Open);
			for (int32 I=0;I<2;++I)
			{
				const FRotator R(0.,P.Yaw+180.*I,0.);
				Piece(2*Id+I,FTransform(R.Quaternion(),P.Center-R.Vector()*P.HalfWidth,FVector(Span/100.,1.,1.)));
			}
		}
		void Bind(AStaticMeshActor* Model,AStaticMeshActor* Plane=nullptr)
		{
			if (!Model) return;
			Hotel=!Plane;
			AStaticMeshActor* Owner=Plane ? Plane : Model;
			auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
			C->SetMobility(EComponentMobility::Movable);
			C->SetStaticMesh(Model->GetStaticMeshComponent()->GetStaticMesh());
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetCastShadow(false);
			C->SetVisibleInRayTracing(false);
			if (Plane) C->SetupAttachment(Plane->GetRootComponent());
			else
			{
				Model->GetStaticMeshComponent()->SetVisibility(false);
				Model->SetActorHiddenInGame(false);
				C->SetAbsolute(true,true,true);
				C->SetWorldTransform(FTransform::Identity);
			}
			C->RegisterComponent();
			Pieces=C;
			if (Plane)
			{
				for (double Side:{-1.,1.})
					for (int32 Row=0;Row<23;++Row)
						Panels.Add(FPanel{FVector(Side*191.2,-1050.+Row*100.5,492.),0.,20.});
			}
			else for (int32 I=3;I<Model->Tags.Num();++I)
			{
				TArray<FString> Fields;
				Model->Tags[I].ToString().ParseIntoArray(Fields,TEXT(","));
				if (Fields.Num()!=6) continue;
				auto N=[&](int32 J){return FCString::Atod(*Fields[J]);};
				for (int32 Level=int32(N(5));Level<7;++Level)
					Panels.Add(FPanel{FVector(N(0),N(1),N(2)+337.*Level),N(3),N(4)});
			}
			for (int32 I=0;I<Panels.Num();++I) Place(I,true);
		}
		void Toggle(int32 Id)
		{
			if (!Panels.IsValidIndex(Id)) return;
			Panels[Id].Target=1.f-Panels[Id].Target;
			Moving.AddUnique(Id);
		}
		void Tick(double Dt)
		{
			if (!Pieces.IsValid()) return;
			for (int32 I=Moving.Num()-1;I>=0;--I)
			{
				auto& P=Panels[Moving[I]];
				P.Open=FMath::FInterpConstantTo(P.Open,P.Target,float(Dt),Hotel ? .95f : 1.65f);
				Place(Moving[I],false);
				if (P.Open==P.Target) Moving.RemoveAtSwap(I);
			}
		}
		int32 Aim(const FVector& Eye,const FVector& Look) const
		{
			if (!Hotel)
			{
				if (FMath::Abs(Look.X)<.45) return -1;
				const double X=Look.X>0. ? 191.2 : -191.2;
				const double D=(X-Eye.X)/Look.X;
				if (D<=0. || D>255.) return -1;
				const FVector Hit=Eye+D*Look;
				const int32 Row=FMath::RoundToInt((Hit.Y+1050.)/100.5);
				if (Row<0 || Row>=23 || FMath::Abs(Hit.Y+1050.-100.5*Row)>29. || FMath::Abs(Hit.Z-466.)>43.) return -1;
				return Row+(X>0. ? 23 : 0);
			}
			if (!Pieces.IsValid() || FVector::DistSquared2D(Eye,Pieces->GetOwner()->GetActorLocation())>5200.*5200.) return -1;
			double Best=270.;
			int32 Id=-1;
			for (int32 I=0;I<Panels.Num();++I)
			{
				const auto& P=Panels[I];
				if (FMath::Abs(Eye.Z-P.Center.Z-120.)>125. || FVector::DistSquared2D(Eye,P.Center)>400.*400.) continue;
				const FVector Axis=FRotator(0.,P.Yaw,0.).Vector();
				const FVector Normal(-Axis.Y,Axis.X,0);
				const double Dot=Look.Dot(Normal);
				if (FMath::Abs(Dot)<.27) continue;
				const double D=(P.Center-Eye).Dot(Normal)/Dot;
				const FVector Relative=Eye+D*Look-P.Center;
				if (D<=0. || D>=Best || FMath::Abs(Relative.Dot(Axis))>P.HalfWidth || Relative.Z<0 || Relative.Z>248.) continue;
				Best=D;Id=I;
			}
			return Id;
		}
	};

	struct FPaperEscalator
	{
		TWeakObjectPtr<AStaticMeshActor> Belt;
		FVector Start,Travel;
		double Count,Direction,Width;
		bool Step(AViceVersaPlayerCharacter* P,double Now,double Dt,bool CanRide) const
		{
			if (!Belt.IsValid()) return false;
			const double Rate=83./Travel.Size();
			const double Cycle=FMath::Fmod(Now*Rate*Count,1.)-.5;
			Belt->SetActorLocation(Start+Travel*(Cycle*Direction/Count),false,nullptr,ETeleportType::TeleportPhysics);
			if (!CanRide || !P->GetCharacterMovement()->IsMovingOnGround()) return false;
			const FVector Foot=P->GetActorLocation()-FVector(0,0,P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
			const FVector Delta=Foot-Start;
			const double Along=(Delta.X*Travel.X+Delta.Y*Travel.Y)/Travel.SizeSquared2D();
			if (Along<-.022 || Along>1.022 || (Along<0 && Direction<0) || (Along>1 && Direction>0)) return false;
			const FVector Off=Delta-Travel*Along;
			if (Off.SizeSquared2D()>Width*Width || FMath::Abs(Off.Z)>25.) return false;
			FVector Move=Travel*(Direction*Rate*Dt);
			if (Move.Z<0.) Move.Z=0.;
			FHitResult Stop;
			P->AddActorWorldOffset(Move,true,&Stop);
			if (Stop.IsValidBlockingHit() && Direction>0.)
			{
				// The parking slopes have raised tread seams. Step over them with swept moves.
				const FVector Before=P->GetActorLocation();
				P->AddActorWorldOffset(FVector(0,0,3),true);
				const double Lift=P->GetActorLocation().Z-Before.Z;
				P->AddActorWorldOffset(Move*(1.-Stop.Time),true);
				P->AddActorWorldOffset(FVector(0,0,-Lift),true);
			}
			return true;
		}
	};

	// TPA aircraft flight tracks are stored in the project's state-grid frame: local metres
	// around the airport reference point (tools/florida/build_state_data.py). The airport
	// actors sit on the GeoReferencing origin, so grid metres are turned into geographic
	// coordinates here and placed in engine space by the GeoReferencing plugin. The portal
	// and landing points in tag[5] are already engine space (converted with the plugin in Phase 2).
	constexpr double TpaLat0 = 27.9754694;
	constexpr double TpaLon0 = -82.5332475;
	constexpr double TpaMetresPerDegLon = 98382.5;
	constexpr double TpaMetresPerDegLat = 110818.6;
	constexpr double TpaOffsetX = 144.0;
	constexpr double TpaOffsetY = -505.0;

	// Grid metres (X, Y) and altitude in cm -> engine space. OutEastYaw is the yaw of true east
	// at that point, to add to grid-north headings. Without a GeoReferencing actor the helper
	// falls back to the old upright layout and its -45 degree yaw offset.
	FVector TpaGridToEngine(UWorld* World,double GridX,double GridY,double AltitudeCm,double& OutEastYaw)
	{
		if (AGeoReferencingSystem* Geo=AGeoReferencingSystem::GetGeoReferencingSystem(World))
		{
			const double Lon=TpaLon0+(GridX-TpaOffsetX)/TpaMetresPerDegLon;
			const double Lat=TpaLat0+(GridY-TpaOffsetY)/TpaMetresPerDegLat;
			FVector Engine;
			Geo->GeographicToEngine(FGeographicCoordinates(Lon,Lat,AltitudeCm/100.0),Engine);
			FVector East,North,Up;
			Geo->GetENUVectorsAtEngineLocation(Engine,East,North,Up);
			OutEastYaw=FMath::RadiansToDegrees(FMath::Atan2(East.Y,East.X));
			return Engine;
		}
		static bool bWarned=false;
		if (!bWarned)
		{
			bWarned=true;
			UE_LOG(LogTemp,Warning,TEXT("ViceVersa: no GeoReferencingSystem in the level; TPA aircraft tracks use the old layout."));
		}
		OutEastYaw=-45.0;
		return FVector(8134827.0+GridX*100.0,-4825420.0-GridY*100.0,AltitudeCm);
	}

	struct FPaperJet
	{
		struct FPose
		{
			double Time;
			FVector Position;
			FRotator Rotation;
		};
		TArray<FPose> Track;
		TWeakObjectPtr<AStaticMeshActor> Hull,Door,Rail,Lip,Wheels;
		FString Gate, Carrier;
		FVector Portal=FVector::ZeroVector, Landing=FVector::ZeroVector;
		FTransform Dock;
		double Departure=0,Phase=0,Remaining=0,Altitude=0;
		bool bDocked=true, bOpen=false;

		void Read(AStaticMeshActor* A)
		{
			const auto& Data=A->Tags;
			Gate=Data[3].ToString();
			const FString Role=Data[1].ToString();
			if (Role.StartsWith(TEXT("Door"))) { Door=A; return; }
			if (Role.StartsWith(TEXT("Rail"))) { Rail=A; return; }
			if (Role.StartsWith(TEXT("Lip"))) { Lip=A; return; }
			if (Role.StartsWith(TEXT("Wheels"))) { Wheels=A; return; }
			if (Data.Num()<7) return;
			Hull=A;
			Dock=A->GetActorTransform();
			Carrier=TEXT("Local");
			Departure=FCString::Atod(*Data[4].ToString());
			TArray<FString> Fields,Rows;
			Data[5].ToString().ParseIntoArray(Fields,TEXT(","));
			if (Fields.Num()!=6) return;
			auto Number=[&Fields](int32 I){return FCString::Atod(*Fields[I]);};
			UWorld* World=A->GetWorld();
			Portal=FVector(Number(0),Number(1),Number(2));
			Landing=FVector(Number(3),Number(4),Number(5));
			for (int32 I=6;I<Data.Num();++I)
			{
				FString Chunk=Data[I].ToString();
				if (Chunk.RemoveFromStart(TEXT("Airline=")))
				{
					Carrier=MoveTemp(Chunk);
					continue;
				}
				Chunk.ParseIntoArray(Rows,TEXT(";"),true);
				for (const auto& Row:Rows)
				{
					Row.ParseIntoArray(Fields,TEXT(","));
					if (Fields.Num()!=7) continue;
					const double X=Number(1),Y=Number(2);
					double EastYaw=0.0;
					const FVector Position=TpaGridToEngine(World,X,Y,1001.0+100.0*Number(3),EastYaw);
					Track.Add(FPose{Number(0),Position,FRotator(Number(6),Number(4)+EastYaw,Number(5))});
				}
			}
		}

		bool Ready() const
		{
			return Hull.IsValid() && Door.IsValid() && Rail.IsValid() && Lip.IsValid() && Wheels.IsValid() && Track.Num()>2;
		}

		static void Show(AStaticMeshActor* A,bool Visible,bool Blocking)
		{
			if (A->IsHidden()==Visible) A->SetActorHiddenInGame(!Visible);
			auto* C=A->GetStaticMeshComponent();
			if (C->IsCollisionEnabled()!=(Visible && Blocking))
				C->SetCollisionProfileName(Visible && Blocking ? TEXT("BlockAll") : TEXT("NoCollision"));
		}

		struct FControls
		{
			double Throttle=0.,Roll=0.,Pitch=0.,Yaw=0.;
			bool Brake=false,Pilot=false;
		};
		double Speed=0.,Heading=0.,Nose=0.,Bank=0.,Gear=0.,Vertical=0.,WaterUntil=0.,Cruise=0.;
		bool Manual=false,Flying=false,GearDown=true,Obstructed=false,LavOpen=false,LavLeaving=false,Movie=false;
		TMap<FName,TWeakObjectPtr<AStaticMeshActor>> Cabin;

		FCollisionQueryParams Query() const
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(VVAircraft),true,Hull.Get());
			for (auto* Part:{Door.Get(),Wheels.Get(),Lip.Get(),Rail.Get()}) Q.AddIgnoredActor(Part);
			for (const auto& Item:Cabin) Q.AddIgnoredActor(Item.Value.Get());
			return Q;
		}
		bool Ground(const FVector& At,double& Z,double Depth=2000000.) const
		{
			FHitResult H;
			if (!Hull->GetWorld()->LineTraceSingleByChannel(H,At+FVector(0,0,55),At-FVector(0,0,Depth),ECC_Visibility,Query())
				|| H.ImpactNormal.Z<.72 || (H.GetActor() && H.GetActor()->ActorHasTag(TEXT("VV_Jet")))) return false;
			Z=H.ImpactPoint.Z+1.;
			return true;
		}
		double WheelsAt(const FVector& At,const FQuat& Rot,double Surface) const
		{
			double Bottom=Surface;
			for (const auto& Foot:{FVector(0,-1340,0),FVector(-315,210,0),FVector(315,210,0)})
			{
				const FVector V=Rot.RotateVector(Foot);
				double Z=Surface;
				Ground(At+FVector(V.X,V.Y,0),Z,220.);
				Bottom=FMath::Max(Bottom,Z-V.Z);
			}
			return Bottom;
		}
		// The root is between the wheels. Sweep the separate swept-wing sections
		// and engines, including their travel when turning on the ground.
		bool Blocked(const FTransform& From,const FTransform& To) const
		{
			const auto Q=Query();
			auto Test=[&](FVector Center,FVector Half)
			{
				return Hull->GetWorld()->SweepTestByChannel(From.TransformPosition(Center),To.TransformPosition(Center),
					To.GetRotation(),ECC_Visibility,FCollisionShape::MakeBox(Half),Q);
			};
			if (Test({0,-50,401},{199,1310,221}) || Test({0,-1605,382},{167,276,161}) ||
				Test({0,1570,460},{141,311,149}) || Test({0,1530,805},{16,223,361}) ||
				Test({0,1514,451},{612,237,17})) return true;
			for (double S:{-1.,1.})
			{
				if (Test({S*577,-230,151},{113,198,112}) || Test({S*419,3,261},{266,340,22}) ||
					Test({S*925,149,261},{254,264,22}) || Test({S*1485,395,261},{306,241,22}) ||
					Test({S*1784,556,351},{12,77,86})) return true;
			}
			return false;
		}

		void TakeControls()
		{
			if (Manual) return;
			Manual=true;
			const FQuat Body=Hull->GetActorQuat();
			// The paper airframe faces -Y, while the controls use +X forward.
			const FRotator Axes=(Body*FRotator(0.,-90.,0.).Quaternion()).Rotator();
			Heading=Axes.Yaw;Nose=Axes.Pitch;Bank=Axes.Roll;
			Flying=Altitude>.4;GearDown=Altitude<32.;
			Speed=Vertical=0.;
			if (bDocked) return;
			for (int32 I=1;I<Track.Num();++I)
			{
				const auto& A=Track[I-1];
				const auto& B=Track[I];
				if (B.Time<=Phase) continue;
				const FVector V=(B.Position-A.Position)/((B.Time-A.Time)*100.);
				Speed=FVector::DotProduct(V,-Body.GetAxisY());
				Vertical=V.Z;
				break;
			}
		}
		bool Stopped() const {return Manual && !bDocked && !Flying && FMath::Abs(Speed)<.08;}
		bool ExitPosition(FVector& Out) const
		{
			if (!Stopped()) return false;
			Out=Hull->GetActorTransform().TransformPosition(FVector(-330,-1240,0));
			double Floor=0.;
			if (!Ground(Out,Floor,270.)) return false;
			Out.Z=Floor+92.;
			return !Hull->GetWorld()->OverlapBlockingTestByChannel(Out,FQuat::Identity,ECC_Pawn,
				FCollisionShape::MakeCapsule(42.f,88.f),Query());
		}

		FTransform Fly(double Dt,const FControls& Input)
		{
			FTransform Pose=Hull->GetActorTransform();
			if (bDocked && (!Input.Pilot || FMath::Abs(Input.Throttle)<.05)) return Pose;
			bDocked=false;bOpen=false;Obstructed=false;
			const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*45.),1,32);
			const double H=Dt/Steps;
			for (int32 I=0;I<Steps;++I)
			{
				double V=Speed;
				if (!Flying)
				{
					if (Input.Brake || !Input.Pilot) V=FMath::FInterpConstantTo(V,0.,H,13.);
					else if (Input.Throttle>.03) V+=Input.Throttle*H*(V<0. ? 8. : 5.8);
					else if (Input.Throttle<-.03) V+=Input.Throttle*H*(V>0. ? 9. : 2.3);
					else V=FMath::FInterpConstantTo(V,0.,H,1.8);
				}
				else V+=H*(Input.Throttle*(Input.Throttle<0. ? 8. : 6.)-2.2*FMath::Sin(FMath::DegreesToRadians(Nose)));
				V=FMath::Clamp(V,Flying ? 24. : -6.,Flying ? 160. : 92.);
				double Yaw=Heading;
				if (!Flying)
				{
					const double Steer=FMath::Clamp(Input.Roll+Input.Yaw,-1.,1.);
					Yaw+=H*Steer*FMath::Clamp(V*4.5,-20.,27.)/(1.+FMath::Abs(V)*.034);
				}
				else Yaw+=H*(Input.Yaw*15.+FMath::Tan(FMath::DegreesToRadians(Bank))*820./FMath::Max(45.,V));
				const double Target=Flying ? Input.Pitch*37. : (V>40. ? FMath::Max(0.,Input.Pitch)*9. : 0.);
				double Pitch=FMath::FInterpConstantTo(Nose,Target,H,23.);
				double Roll=FMath::FInterpConstantTo(Bank,Flying ? Input.Roll*63. : 0.,H,60.);
				bool Air=Flying || (V>=52. && Pitch>=4.);
				const double Climb=V*FMath::Sin(FMath::DegreesToRadians(Pitch))-FMath::Max(0.,47.-V)*1.2;
				double Vz=Air ? FMath::FInterpTo(Vertical,Climb,H,5.) : 0.;
				const FVector Ahead=FRotator(0.,Yaw,0.).Vector();
				FVector Next=Pose.GetTranslation()+100.*H*(Ahead*(V*FMath::Cos(FMath::DegreesToRadians(Pitch)))+FVector(0,0,Vz));
				double Floor=0.;
				const bool Land=Ground(Next,Floor);
				if (!Land && !Air && V<50.)
				{
					Speed=0.;Obstructed=true;break;
				}
				const double Height=Land ? FMath::Max(0.,(Next.Z-Floor)*.01) : 20000.;
				if (!Land) Air=true;
				if (Height<22.)
				{
					const double Limit=FMath::Clamp(Height*2.9,0.,63.);
					Roll=FMath::Clamp(Roll,-Limit,Limit);
					Pitch=FMath::Clamp(Pitch,-Height*3.,9.+Height*1.5);
				}
				if (Land && Air && Height<=.32 && Vz<=0.)
				{
					Air=false;Roll=Pitch=Vz=0.;GearDown=true;
				}
				const FQuat Q=FRotator(Pitch,Yaw,Roll).Quaternion()*FRotator(0.,90.,0.).Quaternion();
				if (Land && (!Air || Height<4.))
				{
					const double Z=WheelsAt(Next,Q,Floor);
					Next.Z=Air ? FMath::Max(Next.Z,Z) : Z;
				}
				const FTransform Candidate(Q,Next);
				if (Blocked(Pose,Candidate))
				{
					Obstructed=true;Speed=Vertical=0.;break;
				}
				Pose=Candidate;
				Speed=V;Heading=FRotator::NormalizeAxis(Yaw);Nose=Pitch;Bank=Roll;
				Vertical=Vz;Flying=Air;Altitude=Land ? FMath::Max(0.,(Next.Z-Floor)*.01) : Height;
			}
			return Pose;
		}

		FPaperCovers Shades;
		double CrewY=-1173.,Stride=0.,Wait=0.,NextService=8.,Aside=0.,HandOff=0.;
		int32 Leg=0,ServedRow=-1;
		bool Offering=false;

		void Serve(double Dt,int32 Seat,const FVector* Passenger)
		{
			Shades.Tick(Dt);
			if (!Cabin.Contains(TEXT("Crew"))) return;
			const FTransform Body=Hull->GetActorTransform();
			auto PosePart=[&](FName Name,const FTransform& Local,bool Visible)
			{
				auto* Obj=Cabin.FindRef(Name).Get();
				if (!Obj) return;
				if (Obj->GetStaticMeshComponent()->IsVisible()!=Visible)
					Obj->GetStaticMeshComponent()->SetVisibility(Visible);
				Show(Obj,Visible,false);
				if (Visible) Obj->SetActorTransform(Local*Body,false,nullptr,ETeleportType::TeleportPhysics);
			};
			const double Before=CrewY;
			if (Cruise<=0.)
			{
				Leg=0;NextService=8.;CrewY=-1173.;Wait=HandOff=0.;ServedRow=-1;
			}
			else if (!Leg && Cruise>=NextService)
			{
				Leg=1;ServedRow=-1;
			}
			const int32 Row=Seat>=0 ? Seat/4 : -1;
			if (Wait>0.) Wait=Row==ServedRow ? FMath::Max(0.,Wait-Dt) : 0.;
			if (Leg!=0 && Wait<=0.)
			{
				const double End=Leg>0 ? 1146. : -1173.;
				CrewY=FMath::FInterpConstantTo(CrewY,End,Dt,98.);
				if (Passenger && Row>=0 && Row!=ServedRow && FMath::Abs(CrewY-(Passenger->Y-65.))<46.)
				{
					Wait=14.;ServedRow=Row;
				}
				else if (CrewY==End)
				{
					Leg=Leg>0 ? -1 : 0;
					if (!Leg) NextService=Cruise+66.;
				}
			}
			Offering=Wait>1. && Row==ServedRow && Row>=0 && HandOff<=0.;
			HandOff=FMath::Max(0.,HandOff-Dt);
			const bool Passing=Passenger && Seat==-1 && FMath::Abs(Passenger->Y-CrewY)<146.;
			Aside=FMath::FInterpConstantTo(Aside,Passing ? 1. : 0.,Dt,4.);
			const bool Active=Leg!=0 || Wait>0.;
			if (Active)
			{
				Stride+=FMath::Abs(CrewY-Before)*.072;
				const double Walk=Wait>0. ? 0. : FMath::Sin(Stride);
				const double Yaw=Aside*90.+(1.-Aside)*(Wait>0. ? (Passenger && Passenger->X>0. ? 135. : -135.) : Leg>0 ? 180. : 0.);
				const FTransform Frame(FRotator(0.,Yaw,0.),FVector(Aside*41.,CrewY,341.6+1.65*Walk*Walk));
				PosePart(TEXT("Crew"),Frame,true);
				for (const double S:{-1.,1.})
				{
					const FTransform Foot(FQuat(FVector::ForwardVector,S*Walk*.40),FVector(S*11.,0.,50.));
					PosePart(S<0 ? TEXT("BootL") : TEXT("BootR"),Foot*Frame,true);
				}
				const double Reach=HandOff>0. ? FMath::Sin(PI*HandOff/.72) : 0.;
				PosePart(TEXT("Service"),FTransform(FVector(0.,-21.-Reach*10.,74.+Reach*5.))*Frame,Aside<.45);
			}
			else if (auto* Crew=Cabin.FindRef(TEXT("Crew")).Get(); Crew && !Crew->IsHidden())
			{
				for (const FName Name:{FName(TEXT("Crew")),FName(TEXT("BootL")),FName(TEXT("BootR")),FName(TEXT("Service"))})
					PosePart(Name,FTransform::Identity,false);
			}
		}

		void CabinEffects(const FTransform& Pose,double Now,double Dt)
		{
			auto Layer=[&](FName Name,bool Visible,FVector Offset)
			{
				auto* A=Cabin.FindRef(Name).Get();
				if (!A) return;
				auto* C=A->GetStaticMeshComponent();
				if (C->IsVisible()!=Visible) C->SetVisibility(Visible);
				Show(A,Visible,Name==TEXT("Lav"));
				if (!Visible) return;
				FTransform T=Pose;
				T.AddToTranslation(Pose.TransformVector(Offset));
				if (!T.Equals(A->GetActorTransform(),.001)) A->SetActorTransform(T,false,nullptr,ETeleportType::TeleportPhysics);
			};
			Layer(TEXT("Glass"),true,FVector::ZeroVector);
			Layer(TEXT("DoorPane"),!bOpen && !Stopped(),FVector::ZeroVector);
			Layer(TEXT("Lav"),!LavOpen,FVector::ZeroVector);
			Layer(TEXT("Tap"),Now<WaterUntil,FVector::ZeroVector);
			// An original paper short. Four layers are instanced across the whole cabin.
			Cruise=Altitude>95. ? Cruise+Dt : 0.;
			const double T=FMath::Fmod(Cruise,133.)-8.;
			Movie=T>=0. && T<36.;
			Layer(TEXT("Film"),Movie,FVector::ZeroVector);
			Layer(TEXT("Sun"),Movie,FVector(10.-T*.52,0.,3.*FMath::Sin(T*.14)));
			Layer(TEXT("Sail"),Movie,FVector(-13.6+T*.75,0.,.43*FMath::Sin(T*2.7)));
			Layer(TEXT("Gulls"),Movie,FVector(11.-.62*T,0.,.69*FMath::Sin(T*1.75)));
		}
		void Update(double Now,double Dt,const FControls& Input,bool Ticket)
		{
			FTransform Pose=Dock;
			if (Manual)
			{
				Pose=Fly(Dt,Input);
				if (bDocked) bOpen=true;
				if (!Flying || Altitude<5.) GearDown=true;
				Gear=FMath::FInterpConstantTo(Gear,GearDown ? 0. : 1.,Dt,Altitude<5. ? 20. : .75);
			}
			else
			{
				Phase=FMath::Fmod(Now-Departure+960.,960.);
				Remaining=960.-Phase;
				bDocked=Phase>=Track.Last().Time;
				bOpen=bDocked && Remaining>3.;
				Altitude=0.;
				if (!bDocked)
				{
					int32 Lo=0,Hi=Track.Num()-1;
					while (Hi-Lo>1)
					{
						const int32 M=(Lo+Hi)/2;
						if (Track[M].Time<=Phase) Lo=M; else Hi=M;
					}
					const FPose& A=Track[Lo];
					const FPose& B=Track[Hi];
					const double T=(Phase-A.Time)/(B.Time-A.Time);
					FVector Pos=FMath::Lerp(A.Position,B.Position,T);
					const FRotator Rot=A.Rotation+(B.Rotation-A.Rotation)*T;
					Altitude=(Pos.Z-1001.)*.01;
					if (Altitude<3.)
					{
						double Floor=0.;
						if (Ground(Pos,Floor,410.)) Pos.Z=FMath::Max(Pos.Z,WheelsAt(Pos,Rot.Quaternion(),Floor));
					}
					Pose=FTransform(Rot,Pos);
				}
				Gear=FMath::SmoothStep(8.,32.,Altitude);
			}
			if (!Pose.Equals(Hull->GetActorTransform(),.001))
				for (AStaticMeshActor* Part:{Hull.Get(),Door.Get()})
					Part->SetActorTransform(Pose,false,nullptr,ETeleportType::TeleportPhysics);
			FTransform G=Pose;
			G.AddToTranslation(Pose.TransformVector(FVector(0,0,186.*Gear)));
			G.SetScale3D(FVector(1.,1.,1.-.79*Gear));
			if (!G.Equals(Wheels->GetActorTransform(),.001))
				Wheels->SetActorTransform(G,false,nullptr,ETeleportType::TeleportPhysics);
			Show(Wheels.Get(),Gear<.999,false);
			Show(Door.Get(),!bOpen && !Stopped(),true);
			Show(Lip.Get(),bOpen,true);
			Show(Rail.Get(),!bOpen || !Ticket,true);
			CabinEffects(Pose,Now,Dt);
		}
	};

	struct FPaperAirTravel
	{
		TArray<FPaperJet> Jets;
		TArray<TWeakObjectPtr<AActor>> Machines;
		TWeakObjectPtr<UGameViewportClient> Port;
		TSharedPtr<SWidget> Panel,Reticle;
		TSharedPtr<STextBlock> Label;
		FString Last,Notice;
		double NoticeEnd=0,PreviousYaw=0;
		int32 Riding=-1,Seat=-1,Menu=0,Choice=0,Cabin=0,NearGate=-1,Exiting=-1,Parked=-1;
		bool bOutside=false,bCamera=false,bAirWalk=false,bFlown=false,bPilot=false,bAtBank=false;
		FVector Relative=FVector::ZeroVector;
		float OldLength=0;
		FVector OldSocket=FVector::ZeroVector,OldOffset=FVector::ZeroVector;
		bool bOldCollision=true;
		FPaperCovers Curtains;
		TArray<FPaperEscalator> Escalators;
		int32 Cover=-1;
		bool Auxiliary(AViceVersaPlayerCharacter* P,FKey Key)
		{
			if (Key==EKeys::B && Cover>=0)
			{
				(Riding<0 ? Curtains : Jets[Riding].Shades).Toggle(Cover);
				return true;
			}
			if (Key!=EKeys::F || Seat<0 || Riding<0) return false;
			auto& J=Jets[Riding];
			if (!J.Offering) return false;
			if (!bTrayDown) UseTray(P,EKeys::T);
			auto& Food=AirportOrders.FindChecked(P);
			Food.Meals.Add(TEXT("Cabin snack box"));
			Food.Drinks.Add(TEXT("Cabin drink"));
			bHasCup=bHasMeal=true;
			J.HandOff=.72;J.Wait=.95;J.Offering=false;
			Flash(P,TEXT("Enjoy your snack and drink!"));
			return true;
		}
		TWeakObjectPtr<AActor> Machine;

		void Bind(AViceVersaPlayerCharacter* P)
		{
			Port=P->GetWorld()->GetGameViewport();
			TMap<FName,FPaperJet> ByGate;
			for (TActorIterator<AStaticMeshActor> It(P->GetWorld());It;++It)
			{
				if (It->ActorHasTag(TEXT("VV_Tickets")) || It->ActorHasTag(TEXT("VV_Bank")) ||
					It->ActorHasTag(TEXT("VV_Computer"))) Machines.Add(*It);
				if (It->ActorHasTag(TEXT("VV_Curtain"))) Curtains.Bind(*It);
				if (It->Tags.Num()==9 && It->Tags[2]==TEXT("VV_Steps"))
				{
					auto N=[&](int32 Index){return FCString::Atod(*It->Tags[Index].ToString());};
					const FVector Start=It->GetActorLocation(), Travel=FVector(N(6),N(7),N(8))-Start;
					if (N(3)>1 && Travel.SizeSquared2D()>10000.)
						Escalators.Add(FPaperEscalator{*It,Start,Travel,N(3),N(4),N(5)});
				}
				if (It->Tags.Num()>=5 && It->Tags[2]==TEXT("VV_CabinPart"))
					ByGate.FindOrAdd(It->Tags[3]).Cabin.Add(It->Tags[4],*It);
				if (It->Tags.Num()>=4 && It->Tags[2]==TEXT("VV_Jet")) ByGate.FindOrAdd(It->Tags[3]).Read(*It);
			}
			for (auto& Entry:ByGate) if (Entry.Value.Ready())
			{
				auto& J=Entry.Value;
				J.Shades.Bind(J.Cabin.FindRef(TEXT("Shade")).Get(),J.Hull.Get());
				Jets.Add(MoveTemp(J));
			}
			UE_LOG(LogTemp,Display,TEXT("VV terminal: %d escalators, %d curtain pairs"),Escalators.Num(),Curtains.Panels.Num());
			Jets.Sort([](const FPaperJet& A,const FPaperJet& B){return A.Departure<B.Departure;});
			UE_LOG(LogTemp,Display,TEXT("VV airport: %d scheduled flights, %d machines"),Jets.Num(),Machines.Num());
		}

		static FString Countdown(double Seconds)
		{
			const int32 S=FMath::CeilToInt(FMath::Max(0.,Seconds));
			return FString::Printf(TEXT("%02d:%02d"),S/60,S%60);
		}
		static const TCHAR* Class(int32 N)
		{
			return N==2 ? TEXT("First") : N==1 ? TEXT("Premium") : TEXT("Economy");
		}
		static int32 Price(int32 N){return N==2 ? 55 : N==1 ? 30 : 15;}
		static int32 Section(int32 I){return I<12 ? 2 : I<32 ? 1 : 0;}
		static FString SeatName(int32 I){return FString::Printf(TEXT("%d%c"),1+I/4,'A'+I%4);}
		static FVector Place(int32 I)
		{
			const int32 Row=I/4;
			const double X[]={-150.,-87.,87.,150.};
			return FVector(X[I%4],-1049.+Row*95.5+FMath::Min(Row,3)*31.6+FMath::Clamp(Row-3,0,5)*11.1,394.);
		}
		int32 Booked(const FPhonePrefs& S) const
		{
			return Jets.IndexOfByPredicate([&](const FPaperJet& J){return S.BoardingPass.StartsWith(J.Gate+TEXT("/"));});
		}
		static int32 Tier(const FPhonePrefs& S){return FMath::Clamp(FCString::Atoi(*S.BoardingPass.Right(1)),0,2);}
		void Flash(AViceVersaPlayerCharacter* P,const FString& S)
		{
			Notice=S;
			NoticeEnd=P->GetWorld()->GetTimeSeconds()+2.7;
		}
		void Clear()
		{
			if (Port.IsValid() && Panel) Port->RemoveViewportWidgetContent(Panel.ToSharedRef());
			if (Port.IsValid() && Reticle) Port->RemoveViewportWidgetContent(Reticle.ToSharedRef());
			Reticle.Reset();Label.Reset();Panel.Reset();Last.Reset();
		}
		void Display(const FString& Message,bool Aim=false)
		{
			if (!Port.IsValid()) return;
			if (Message.IsEmpty()) { if (Panel) Clear();return; }
			if (!Aim && Reticle) {Port->RemoveViewportWidgetContent(Reticle.ToSharedRef());Reticle.Reset();}
			if (Aim && !Reticle)
			{
				Reticle=SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBrush")).HAlign(HAlign_Center).VAlign(VAlign_Center)
					.Visibility(EVisibility::HitTestInvisible)
					[SNew(STextBlock).Text(FText::FromString(TEXT("+"))).Font(FCoreStyle::GetDefaultFontStyle("Bold",18))
					 .ShadowOffset(FVector2D(1,1)).ShadowColorAndOpacity(FLinearColor::Black)];
				Port->AddViewportWidgetContent(Reticle.ToSharedRef(),6);
			}
			if (Last==Message) return;
			Last=Message;
			if (!Panel)
			{
				Panel=SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBrush")).HAlign(HAlign_Center).VAlign(VAlign_Bottom)
					.Visibility(EVisibility::HitTestInvisible).Padding(FMargin(0,0,0,32))
					[SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
					 .BorderBackgroundColor(FLinearColor(.024f,.53f,.56f)).Padding(FMargin(3,3,3,6))
					 [SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
					  .BorderBackgroundColor(FLinearColor(.009f,.037f,.074f)).Padding(FMargin(18,10))
					  [SAssignNew(Label,STextBlock).Font(FCoreStyle::GetDefaultFontStyle("Bold",14))
					   .ColorAndOpacity(FLinearColor(1,.94f,.79f)).Justification(ETextJustify::Center)]]];
				Port->AddViewportWidgetContent(Panel.ToSharedRef(),5);
			}
			Label->SetText(FText::FromString(Message));
		}

		void Camera(AViceVersaPlayerCharacter* P,bool Enable)
		{
			if (bCamera==Enable) return;
			auto* Boom=P->FindComponentByClass<USpringArmComponent>();
			if (!Boom) return;
			bCamera=Enable;
			if (Enable)
			{
				OldLength=Boom->TargetArmLength;OldSocket=Boom->SocketOffset;OldOffset=Boom->TargetOffset;bOldCollision=Boom->bDoCollisionTest;
				Boom->TargetArmLength=0.f;Boom->SocketOffset=FVector::ZeroVector;
				Boom->TargetOffset=FVector(0,0,63);Boom->bDoCollisionTest=false;
			}
			else
			{
				Boom->TargetArmLength=OldLength;Boom->SocketOffset=OldSocket;Boom->TargetOffset=OldOffset;Boom->bDoCollisionTest=bOldCollision;
			}
			if (auto* Cam=P->FindComponentByClass<UCameraComponent>())
				Cam->SetRelativeLocationAndRotation(FVector::ZeroVector,FRotator::ZeroRotator);
		}

		static void Freeze(AViceVersaPlayerCharacter* P,bool Lock)
		{
			auto* Movement=P->GetCharacterMovement();
			Movement->StopMovementImmediately();
			P->SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
			if (Lock) Movement->DisableMovement();
			P->GetCapsuleComponent()->SetCollisionEnabled(Lock ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
			if (!Lock) Movement->SetMovementMode(MOVE_Walking);
		}
		// A single movable place setting per aircraft snaps to the occupied seat.
		// Front-row trays hinge on the forward screen stand.
		bool bTrayDown=false,bHasCup=false,bHasMeal=false;
		double TrayTime=0.;
		void TrayPose(double Dt)
		{
			const auto& Jet=Jets[Riding];
			const FTransform Body=Jet.Hull->GetActorTransform();
			TrayTime=FMath::FInterpConstantTo(TrayTime,bTrayDown ? 1. : 0.,Dt,1.8);
			const double T=FMath::SmoothStep(0.,1.,TrayTime);
			FVector Hinge=Place(Seat<4 ? FMath::Max(Seat,0) : Seat-4);
			Hinge.Y+=Seat<4 ? -58.4 : 37.1;
			Hinge.Z=387.2+19.8*T;
			const FQuat Fold(FVector::ForwardVector,(1.-T)*HALF_PI);
			const FTransform Pose(Body.GetRotation()*Fold,Body.TransformPosition(Hinge));
			for (const FName Part:{FName(TEXT("Table")),FName(TEXT("Cup")),FName(TEXT("Snack"))})
			{
				auto* Obj=Jet.Cabin.FindRef(Part).Get();
				if (!Obj) continue;
				const bool Visible=Seat>=0 && (Part==TEXT("Table") || (TrayTime>=1. && (Part==TEXT("Cup") ? bHasCup : bHasMeal)));
				if (Visible && !Pose.Equals(Obj->GetActorTransform(),.001))
					Obj->SetActorTransform(Pose,false,nullptr,ETeleportType::TeleportPhysics);
				if (Obj->GetStaticMeshComponent()->IsVisible()!=Visible)
					Obj->GetStaticMeshComponent()->SetVisibility(Visible);
				FPaperJet::Show(Obj,Visible,false);
			}
		}
		bool UseTray(AViceVersaPlayerCharacter* P,FKey Key)
		{
			if (Seat<0) return false;
			if (Key==EKeys::T || Key==EKeys::Gamepad_DPad_Down)
			{
				bTrayDown=!bTrayDown;
				bHasCup=bHasMeal=false;
				bOutside=false;
				const double Gap=Seat<4 ? 58.4 : Place(Seat).Y-Place(Seat-4).Y-37.1;
				const double Pitch=FMath::RadiansToDegrees(FMath::Atan2(bTrayDown ? -53. : -34.,Gap-(bTrayDown ? 12. : 0.)));
				P->GetController()->SetControlRotation(FRotator(Pitch,Jets[Riding].Hull->GetActorRotation().Yaw-90.,0.));
				return true;
			}
			const bool Drink=Key==EKeys::Right || Key==EKeys::Gamepad_DPad_Right;
			if (!bTrayDown || (!Drink && Key!=EKeys::Left && Key!=EKeys::Gamepad_DPad_Left)) return false;
			if (TrayTime<1.) return true;
			auto& Order=AirportOrders.FindChecked(P);
			auto& Items=Drink ? Order.Drinks : Order.Meals;
			bool& Placed=Drink ? bHasCup : bHasMeal;
			if (Items.IsEmpty()) Flash(P,Drink ? TEXT("No drinks left") : TEXT("No food left"));
			else if (Placed)
			{
				Flash(P,FString(Drink ? TEXT("Drank ") : TEXT("Ate "))+Items.Pop());
				Placed=false;
			}
			else
			{
				Placed=true;
				Flash(P,Items.Last());
			}
			return true;
		}
		void TakeSeat(AViceVersaPlayerCharacter* P,int32 Index)
		{
			Seat=Index;bPilot=Index==-2;bAirWalk=false;bOutside=false;
			Freeze(P,true);
			if (bPilot) Jets[Riding].TakeControls();
			Relative=bPilot ? FVector(-72.,-1483.,395.) : Index==-3 ? FVector(23.,1407.,393.) : Place(Index);
			const double LookDown=Index<0 ? -3. : Index>=4 && Index<16 ? -20. : -27.;
			P->GetController()->SetControlRotation(FRotator(LookDown,Jets[Riding].Hull->GetActorRotation().Yaw-90.,0.));
		}
		void Stand(AViceVersaPlayerCharacter* P)
		{
			if (bPilot && Jets[Riding].bDocked) Jets[Riding].Manual=false;
			Relative=FVector(0.,Seat==-3 ? 1312. : bPilot ? -1358. : Relative.Y,432.);
			const bool WasPassenger=Seat>=0;
			Seat=-1;bOutside=false;bPilot=false;
			if (WasPassenger)
			{
				bTrayDown=bHasCup=bHasMeal=false;
				TrayTime=0.;
				TrayPose(0.);
			}
			auto& J=Jets[Riding];
			bAirWalk=!J.bOpen || Relative.Y>1280.;
			P->SetActorLocation(J.Hull->GetActorTransform().TransformPosition(Relative),false,nullptr,ETeleportType::TeleportPhysics);
			if (!bAirWalk) Freeze(P,false);
			if (auto* Cam=P->FindComponentByClass<UCameraComponent>())
				Cam->SetRelativeLocationAndRotation(FVector::ZeroVector,FRotator::ZeroRotator);
		}
		int32 AimAt(AViceVersaPlayerCharacter* P) const
		{
			const FTransform Frame=Jets[Riding].Hull->GetActorTransform();
			const FVector Start=Relative+FVector(0,0,63);
			const FVector Ray=FRotator(0.,-Frame.Rotator().Yaw,0.).RotateVector(P->GetControlRotation().Vector());
			int32 Pick=-1;
			double Best=1.;
			for (int32 I=0;I<88;++I)
			{
				const FVector Chair=Place(I);
				if (FMath::Abs(Chair.Y-Start.Y)>235.) continue;
				for (FVector Target:{Chair,Chair+FVector(0,21,42),Chair+FVector(0,22,73)})
				{
					const FVector To=Target-Start;
					const double Forward=FVector::DotProduct(To,Ray);
					if (Forward<12. || Forward>285.) continue;
					const double Score=(To-Forward*Ray).SizeSquared()/900.+Forward*.00042;
					if (Score<Best) {Best=Score;Pick=I;}
				}
			}
			return Pick;
		}
		void Follow(AViceVersaPlayerCharacter* P,double Dt,double Forward,double Turn)
		{
			auto& J=Jets[Riding];
			auto* PC=P->GetController();
			const FTransform T=J.Hull->GetActorTransform();
			const double Yaw=T.Rotator().Yaw;
			FRotator Look=PC->GetControlRotation();
			Look.Yaw+=FMath::FindDeltaAngleDegrees(PreviousYaw,Yaw);
			PreviousYaw=Yaw;PC->SetControlRotation(Look);
			if (bAirWalk)
			{
				// Walk in the cabin frame. A world-space walking base cannot keep up
				// with a banking aircraft at cruise speed.
				const FRotator View(0.,Look.Yaw-Yaw,0.);
				const FVector Motion=View.RotateVector(FVector(Forward,Turn,0.)).GetClampedToMaxSize(1.);
				Relative+=Motion*(Dt*225.);
				const bool Inside=Relative.Y-Motion.Y*(Dt*225.)>1241.;
				Relative.Y=FMath::Clamp(Relative.Y,!J.LavOpen && Inside ? 1296. : -1410.,J.LavOpen || Inside ? 1330. : 1180.);
				Relative.X=FMath::Clamp(Relative.X,-11.,11.);
			}
			if (Seat==-1 && !bAirWalk) return;
			P->SetActorLocation(T.TransformPosition(Relative),false,nullptr,ETeleportType::TeleportPhysics);
			if (auto* Cam=P->FindComponentByClass<UCameraComponent>())
			{
				if (bOutside)
				{
					const FVector Center=T.TransformPosition(FVector(0,0,425));
					const FVector Behind=FRotator(0.,Yaw,0.).RotateVector(FVector(-900,4250,1120));
					FVector Eye=Center+Behind;
					FHitResult Wall;
					if (P->GetWorld()->LineTraceSingleByChannel(Wall,Center,Eye,ECC_Visibility,J.Query()))
						Eye=Wall.ImpactPoint-Behind.GetSafeNormal()*26.;
					Cam->SetWorldLocationAndRotation(Eye,(Center-Eye).Rotation());
				}
				else
				{
					const FVector Eye=T.TransformPosition(Relative+FVector(0,0,bAirWalk ? 63. : 67.));
					const FQuat View=T.GetRotation()*FRotator(0.,-Yaw,0.).Quaternion()*Look.Quaternion();
					Cam->SetWorldLocationAndRotation(Eye,View);
				}
			}
		}
		bool Input(AViceVersaPlayerCharacter* P,FKey Key)
		{
			if (Jets.IsEmpty() || !P->GetController()) return false;
			auto& Phone=RetailSessions().FindChecked(P);
			auto& S=Phone.Prefs;
			const int32 Pass=Booked(S);
			const bool OK=Key==EKeys::E || Key==EKeys::Gamepad_FaceButton_Left;
			const bool Back=Key==EKeys::RightMouseButton || Key==EKeys::Gamepad_FaceButton_Right;
			const int32 Dir=(Key==EKeys::Left || Key==EKeys::Gamepad_DPad_Left) ? -1 : 1;
			if (Riding>=0)
			{
				if (Seat!=-1)
				{
					if (UseTray(P,Key)) return true;
					if (Back && Seat!=-3) bOutside=!bOutside;
					if (OK)
					{
						if (Seat==-3) Flash(P,TEXT("Flushed. Face the basin to wash your hands."));
						Stand(P);
					}
				}
				else if (OK)
				{
					const int32 I=AimAt(P);
					auto& J=Jets[Riding];
					const double Aim=FVector::DotProduct(P->GetControlRotation().Vector().GetSafeNormal2D(),J.Hull->GetActorRightVector().GetSafeNormal2D());
					if (Relative.Y>1280.)
					{
						if (Aim<-.52) {J.LavOpen=true;J.LavLeaving=true;}
						else if (Aim>.55) TakeSeat(P,-3);
						else { J.WaterUntil=P->GetWorld()->GetTimeSeconds()+2.6;Flash(P,TEXT("Washing hands")); }
					}
					else if (Relative.Y>1130. && Aim>.38) {J.LavOpen=true;J.LavLeaving=false;}
					else if (Relative.Y<-1275.) TakeSeat(P,-2);
					else if (Relative.Y<-1140. && J.Stopped())
					{
						FVector Foot;
						if (!J.ExitPosition(Foot)) {Flash(P,TEXT("No clear ground beside the door."));return true;}
						if (Pass==Riding)
						{
							auto Next=S;Next.BoardingPass.Reset();
							if (!CommitPrefs(Phone,Next)) {Flash(P,TEXT("Could not save the trip."));return true;}
						}
						P->SetActorLocation(Foot,false,nullptr,ETeleportType::TeleportPhysics);
						Freeze(P,false);Camera(P,false);Riding=-1;bAirWalk=bFlown=false;
					}
					else if (I>=0 && (bFlown || (Pass==Riding && Tier(S)>=Section(I)))) TakeSeat(P,I);
					else if (I>=0) Flash(P,TEXT("Choose a seat in your cabin or upgrade at the gate."));
				}
				return true;
			}
			if (Parked>=0 && OK && Jets[Parked].Stopped())
			{
				Riding=Parked;Parked=-1;
				auto& J=Jets[Riding];PreviousYaw=J.Hull->GetActorRotation().Yaw;
				Freeze(P,true);bAirWalk=bFlown=true;Relative=FVector(0,-1240,432);
				P->GetController()->SetControlRotation(FRotator(0.,PreviousYaw+90.,0.));
				return true;
			}
			if (!Machine.IsValid() && NearGate<0) return false;
			if (Phone.bRaised || Phone.bInView || P->IsDriving()) return false;
			if (Back) {Menu=0;Notice.Reset();return true;}
			if (!Menu)
			{
				if (!OK) return false;
				Choice=0;Cabin=0;
				if (bAtBank) Menu=4;
				else if (Pass>=0) {Menu=3;Choice=0;}
				else
				{
					Menu=1;
					if (NearGate>=0) Choice=NearGate;
					else for (int32 I=1;I<Jets.Num();++I) if (Jets[I].Remaining<Jets[Choice].Remaining) Choice=I;
				}
				return true;
			}
			if (Menu==1)
			{
				if (OK) Menu=2;
				else Choice=(Choice+Dir+Jets.Num())%Jets.Num();
			}
			else if (Menu==2)
			{
				if (!OK) Cabin=(Cabin+Dir+3)%3;
				else if (Pass<0)
				{
					const auto& J=Jets[Choice];
					if (J.Manual) Flash(P,TEXT("This aircraft is off schedule."));
					else if (S.Cash<Price(Cabin)) Flash(P,TEXT("Insufficient cash. Select a lower fare or visit the ATM."));
					else if (J.Remaining<8.) Flash(P,TEXT("Boarding closed. Select the next departure."));
					else
					{
						auto Next=S;Next.Cash-=Price(Cabin);Next.BoardingPass=J.Gate+TEXT("/")+FString::FromInt(Cabin);
						if (CommitPrefs(Phone,Next)) {Menu=3;Choice=0;Flash(P,TEXT("Ticket issued. Your pass is saved."));}
						else Flash(P,TEXT("Purchase failed. No charge."));
					}
				}
			}
			else if (Menu==3 && Pass>=0)
			{
				if (!OK) Choice=(Choice+Dir+3)%3;
				else if (Choice==0)
				{
					auto& J=Jets[Pass];
					// Only transfer to the public end of the jetway. Walk aboard.
					P->SetActorLocation(J.Portal+FVector(0,0,93),false,nullptr,ETeleportType::TeleportPhysics);
					P->GetController()->SetControlRotation(FRotator(0.,(J.Landing-J.Portal).Rotation().Yaw,0.));
					Menu=0;Machine.Reset();NearGate=Pass;
					Flash(P,J.bOpen ? TEXT("Follow the bridge and choose a seat.") : TEXT("At your gate. Wait here for boarding."));
				}
				else if (Choice==1)
				{
					auto Next=S;Next.Cash+=Price(Tier(S));Next.BoardingPass.Reset();
					if (CommitPrefs(Phone,Next)) {Menu=0;Flash(P,TEXT("Fare refunded to your wallet."));}
					else Flash(P,TEXT("Refund could not be saved."));
				}
				else
				{
					const int32 Old=Tier(S);
					if (Old==2) {Flash(P,TEXT("You already have First Class."));return true;}
					auto Next=S;Next.Cash-=Price(Old+1)-Price(Old);
					Next.BoardingPass=Jets[Pass].Gate+TEXT("/")+FString::FromInt(Old+1);
					if (Next.Cash<0) Flash(P,TEXT("Not enough cash for this upgrade."));
					else Flash(P,CommitPrefs(Phone,Next) ? TEXT("Class upgraded.") : TEXT("Upgrade could not be saved."));
				}
			}
			else if (Menu==4)
			{
				if (!OK) Choice=(Choice+Dir+6)%6;
				else
				{
					const int32 Amounts[]={10,20,50,-10,-20,-50};
					const int32 Amount=Amounts[Choice];
					auto Next=S;
					if (Amount>Next.Cash || -Amount>Next.Bank) Flash(P,TEXT("Insufficient funds. Balance unchanged."));
					else
					{
						Next.Cash-=Amount;Next.Bank+=Amount;
						Flash(P,CommitPrefs(Phone,Next) ? TEXT("Transfer complete.") : TEXT("Transfer failed. Balance unchanged."));
					}
				}
			}
			return true;
		}

		bool Step(AViceVersaPlayerCharacter* P,double Dt,double Forward,double Turn)
		{
			if (Jets.IsEmpty() || !P->GetController()) return false;
			auto& Phone=RetailSessions().FindChecked(P);
			const auto& S=Phone.Prefs;
			const double Time=P->GetWorld()->GetTimeSeconds();
			const int32 Pass=Booked(S);
			const FVector Pos=P->GetActorLocation();
			bool NearDoor=false;
			const bool Free=!P->IsDriving() && !Phone.bRaised && !Phone.bInView && !WheelUp(P) && !InSea(P);
			bool OnBelt=false;
			for (const auto& Belt:Escalators) OnBelt|=Belt.Step(P,Time,Dt,Free && Riding<0 && !OnBelt);
			Curtains.Tick(Dt);
			Cover=Free && Riding<0 ? Curtains.Aim(Pos+FVector(0.,0.,63.),P->GetControlRotation().Vector()) : -1;
			const int32 OldGate=NearGate;
			const auto OldMachine=Machine;
			NearGate=-1;Parked=-1;Machine.Reset();bAtBank=false;
			for (int32 I=0;I<Jets.Num();++I)
			{
				auto& J=Jets[I];
				if (!J.Ready()) continue;
				const bool WasOpen=J.bOpen;
				const FVector At=J.Dock.InverseTransformPosition(Pos);
				const bool OnLip=FMath::Abs(At.Y+1240.)<120. && At.X>=-553. && At.X<-174. && At.Z>349. && At.Z<566.;
				if (Exiting==I && (At.X<-575. || At.X>0. || FMath::Abs(At.Y+1240.)>175.)) Exiting=-1;
				FPaperJet::FControls Controls;
				if (bPilot && Riding==I)
				{
					if (auto* PC=Cast<APlayerController>(P->GetController()))
					{
						auto Axis=[PC](FKey A,FKey B){return double(PC->IsInputKeyDown(A))-double(PC->IsInputKeyDown(B));};
						Controls.Pilot=true;Controls.Throttle=Forward;Controls.Roll=Turn;
						Controls.Pitch=FMath::Clamp(Axis(EKeys::Up,EKeys::Down)+PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY),-1.,1.);
						Controls.Yaw=Axis(EKeys::Right,EKeys::Left);
						Controls.Brake=PC->IsInputKeyDown(EKeys::SpaceBar) || PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom);
						if (J.Flying && PC->WasInputKeyJustPressed(EKeys::G)) J.GearDown=!J.GearDown;
					}
				}
				if (J.LavOpen && (Riding!=I || (J.LavLeaving ? Relative.Y<1179. : (Relative.Y>1298. || Relative.Y<1110.)))) J.LavOpen=false;
				J.Update(Time,Dt,Controls,Pass==I || Riding==I || Exiting==I);
				J.Serve(Dt,Riding==I ? Seat : -1,Riding==I ? &Relative : nullptr);
				if (Riding<0 && Free && J.Stopped())
				{
					const FVector Foot=J.Hull->GetActorTransform().TransformPosition(FVector(-330,-1240,92));
					if (FVector::Dist(Pos,Foot)<230.) Parked=I;
				}
				const bool InCabin=FMath::Abs(At.X)<190. && At.Y>=-1550. && At.Y<1460. && At.Z>349. && At.Z<580.;
				if (J.bOpen && (OnLip || InCabin))
				{
					NearDoor=true;
					if (InCabin && Riding<0 && Pass==I && !P->IsDriving())
					{
						Riding=I;PreviousYaw=J.Hull->GetActorRotation().Yaw;
						bFlown=false;Menu=0;
					}
				}
				if (Riding==I)
				{
					if (Seat==-1 && !bAirWalk) Relative=At;
					// Keep the walking capsule from stepping up onto the bowl while docked.
					if (J.bOpen && Seat==-1 && !bAirWalk && J.LavOpen && At.Y>1270.)
					{
						Freeze(P,true);bAirWalk=true;Relative.Z=432.;
					}
					if (J.bOpen && bAirWalk && Seat==-1 && Relative.Y<1179.)
					{
						bAirWalk=false;Freeze(P,false);
						if (auto* Cam=P->FindComponentByClass<UCameraComponent>())
							Cam->SetRelativeLocationAndRotation(FVector::ZeroVector,FRotator::ZeroRotator);
					}
					if (!J.bOpen && WasOpen && !bAirWalk && Seat==-1)
					{
						Relative=FVector(0.,FMath::Clamp(At.Y,-1410.,1330.),432.);
						bAirWalk=true;Freeze(P,true);
					}
					if (!J.bDocked) bFlown=true;
					if (J.bOpen && !WasOpen && bFlown)
					{
						if (bAirWalk) Stand(P);
						auto Next=S;Next.BoardingPass.Reset();
						const bool Saved=CommitPrefs(Phone,Next);
						Flash(P,Saved ? TEXT("Welcome back to Tampa. Exit through the forward door.") : TEXT("Landed. Pass could not be cleared."));
					}
					if (J.bOpen && Seat==-1 && !bAirWalk && !InCabin)
					{
						if (bFlown) Exiting=I;
						Riding=-1;bFlown=false;
					}
				}
				if (Riding<0 && OnLip && !J.bOpen && WasOpen)
					P->SetActorLocation(J.Landing+FVector(0,0,92),false,nullptr,ETeleportType::TeleportPhysics);
				if (Riding<0 && Free && (FVector::Dist(Pos,J.Portal+FVector(0,0,90))<305. ||
					FVector::Dist(Pos,J.Landing+FVector(0,0,90))<250.))
					NearGate=I;
			}
			if (Riding<0 && Free)
			{
				double Best=222.;
				for (auto& M:Machines)
				{
					if (!M.IsValid()) continue;
					const FVector Delta=M->GetActorLocation()+FVector(0,0,88)-Pos;
					if (Delta.Size()>=Best || FVector::DotProduct(Delta,M->GetActorRightVector())<12.) continue;
					if (M->ActorHasTag(TEXT("VV_Computer")))
					{
						const FVector Monitor=M->GetActorTransform().TransformPosition(FVector(63,-11,129));
						const FVector Aim=(Monitor-Pos-FVector(0,0,62)).GetSafeNormal();
						if (!(Menu && OldMachine==M) && FVector::DotProduct(Aim,P->GetControlRotation().Vector())<.965) continue;
						NearGate=Jets.IndexOfByPredicate([&](const FPaperJet& J){return J.Gate==M->Tags.Last().ToString();});
					}
					Best=Delta.Size();Machine=M;bAtBank=M->ActorHasTag(TEXT("VV_Bank"));
				}
			}
			if (OldMachine!=Machine || NearGate!=OldGate)
			{
				Menu=0;
				if (Machine.IsValid() && OldMachine!=Machine) Notice.Reset();
			}
			if (Riding>=0 && Phone.bInView) StowPhone(P,Phone);
			Camera(P,Riding>=0 || (NearDoor && Free));
			FString Line;
			if (Riding>=0)
			{
				auto& J=Jets[Riding];
				Follow(P,Dt,Forward,Turn);
				if (Seat>=0) TrayPose(Dt);
				if (Seat>=0 || Seat==-1)
				{
					const FVector Look=FRotator(0.,-J.Hull->GetActorRotation().Yaw,0.).RotateVector(P->GetControlRotation().Vector());
					Cover=J.Shades.Aim(Relative+FVector(0,0,Seat==-1 ? 63. : 67.),Look);
				}
				const FString Status=J.Manual ? FString::Printf(TEXT("%s   %.0f km/h   %.0f m   Gear %s"),
					J.Obstructed?TEXT("Blocked"):J.Flying?TEXT("Free flight"):J.bDocked?TEXT("At gate"):TEXT("Ground"),
					J.Speed*3.6,J.Altitude,J.GearDown?TEXT("down"):TEXT("up")) : J.bOpen ? (bFlown ? FString(TEXT("Arrived")) : FString(TEXT("Departing in "))+Countdown(J.Remaining)) :
					(J.Altitude>3. ? FString::Printf(TEXT("In flight   %.0f m"),(J.Hull->GetActorLocation().Z-1001.)*.01) :
					J.bDocked ? FString(TEXT("Doors closed")) : J.Phase<164. ? FString(TEXT("Taxi out")) :
					J.Phase<200. ? FString(TEXT("Takeoff")) : FString(TEXT("Return to gate")));
				Line=FString::Printf(TEXT("%s    /    %s    /    %s\n"),*J.Carrier,*J.Gate,*Status);
				if (bPilot)
				{
					Line+=J.Flying ? TEXT("W/S speed    A/D bank    Up/Down pitch    Left/Right rudder    G gear") :
						TEXT("W throttle    S brake/reverse    A/D steer    Space stop    Up lift at 188 km/h");
					Line+=TEXT("\nE or X   Stand      RMB or B   View");
				}
				else if (Seat==-3) Line+=TEXT("Lavatory   /   E or X   Flush and stand");
				else if (Seat==-1 && Relative.Y>1280.)
				{
					const double Aim=FVector::DotProduct(P->GetControlRotation().Vector().GetSafeNormal2D(),J.Hull->GetActorRightVector().GetSafeNormal2D());
					Line+=Aim<-.52 ? TEXT("E or X   Open door to aisle") : Aim>.55 ? TEXT("E or X   Use toilet") : TEXT("E or X   Wash hands");
				}
				else if (Seat==-1 && Relative.Y>1130. && FVector::DotProduct(P->GetControlRotation().Vector(),J.Hull->GetActorRightVector())>.38)
					Line+=J.LavOpen ? TEXT("Walk into the lavatory") : TEXT("E or X   Open lavatory");
				else if (Seat==-1 && J.Stopped() && Relative.Y<-1140. && Relative.Y>=-1275.) Line+=TEXT("E or X   Disembark");
				else if (Seat>=0)
				{
					Line+=FString::Printf(TEXT("%s  %s    E/X stand    RMB/B view    T/D-pad down  %s tray"),
						Class(Section(Seat)),*SeatName(Seat),bTrayDown ? TEXT("Stow") : TEXT("Lower"));
					if (bTrayDown)
						Line+=FString::Printf(TEXT("\nLeft   %s        Right   %s"),bHasMeal ? TEXT("Eat") : TEXT("Place food"),bHasCup ? TEXT("Drink") : TEXT("Place drink"));
				}
				else if (Relative.Y<-1275.) Line+=TEXT("Flight deck     E or X   Take over controls");
				else
				{
					const int32 I=AimAt(P);
					if (I<0) Line+=TEXT("Look at a seat and press E or X    /    Flight deck at front");
					else Line+=FString::Printf(TEXT("%s   %s     %s"),Class(Section(I)),*SeatName(I),
						bFlown || Tier(S)>=Section(I) ? TEXT("E or X   Sit") : TEXT("Upgrade at gate"));
				}
			}
			else if (Parked>=0) Line=TEXT("E or X   Board parked aircraft");
			else if (Menu==4)
			{
				const TCHAR* Tasks[]={TEXT("Deposit $10"),TEXT("Deposit $20"),TEXT("Deposit $50"),TEXT("Withdraw $10"),TEXT("Withdraw $20"),TEXT("Withdraw $50")};
				Line=FString::Printf(TEXT("ATM    /    Account $%d    /    Cash $%d\n<    %s    >"),S.Bank,S.Cash,Tasks[Choice]);
			}
			else if (Menu==1)
			{
				Line=TEXT("TPA     /     LOCAL ROUND TRIPS     /     DEPARTS IN\n");
				for (int32 I=0;I<Jets.Num();++I)
				{
					const auto& J=Jets[I];
					Line+=FString::Printf(TEXT("%s   %s   %s    %s    %s  %s\n"),I==Choice?TEXT(">"):TEXT(" "),*J.Gate,*J.Carrier,
						J.Manual?TEXT("--:--"):*Countdown(J.Remaining),J.Manual?TEXT("Unavailable"):J.bOpen?TEXT("Boarding"):TEXT("Scheduled"),I==Choice?TEXT("<"):TEXT(" "));
				}
			}
			else if (Menu==2)
			{
				Line=FString::Printf(TEXT("%s    /    %s    /    Cash $%d\n<   %s    $%d    Rows %s   >\nE or X   Buy ticket"),*Jets[Choice].Carrier,
					*Jets[Choice].Gate,S.Cash,Class(Cabin),Price(Cabin),Cabin==0?TEXT("9-22"):Cabin==1?TEXT("4-8"):TEXT("1-3"));
			}
			else if (Menu==3 && Pass>=0)
			{
				const auto& J=Jets[Pass];
				const int32 Level=Tier(S);
				const FString Upgrade=Level<2 ? FString::Printf(TEXT("Upgrade to %s  $%d"),Class(Level+1),Price(Level+1)-Price(Level)) : FString(TEXT("First class"));
				Line=FString::Printf(TEXT("BOARDING PASS    /    %s   %s    /    %s    /    %s\n<    %s    >"),
					*J.Carrier,*J.Gate,Class(Level),*Countdown(J.Remaining),Choice==0?TEXT("Go to gate"):Choice==1?TEXT("Cancel and refund"):*Upgrade);
			}
			else if (bAtBank) Line=TEXT("ATM     /     E or X   Account and cash");
			else if (Machine.IsValid() && NearGate<0) Line=TEXT("TICKETS     /     E or X   Departures and boarding passes");
			else if (NearGate>=0)
			{
				auto& J=Jets[NearGate];
				Line=FString::Printf(TEXT("%s   %s   /   %s   /   %s\nE or X   Tickets and passes"),*J.Carrier,*J.Gate,*Countdown(J.Remaining),
					!J.bOpen ? TEXT("Gate closed") : Pass==NearGate ? TEXT("Board now") : TEXT("Ticket required"));
			}
			if (Riding>=0 && Seat>=0 && Jets[Riding].Offering) Line+=TEXT("\nF   Accept snack and drink");
			if (Cover>=0)
			{
				const auto& Bank=Riding>=0 ? Jets[Riding].Shades : Curtains;
				const bool Open=Bank.Panels.IsValidIndex(Cover) && Bank.Panels[Cover].Target>.5f;
				if (!Line.IsEmpty()) Line+=TEXT("\n");
				Line+=Bank.Hotel ? (Open ? TEXT("B   Draw curtains") : TEXT("B   Open curtains")) : (Open ? TEXT("B   Pull shade down") : TEXT("B   Raise shade"));
			}
			if (OnBelt && Line.IsEmpty()) Line=TEXT("Escalator    /    Ride to the landing or walk");
			if (Menu>0) Line+=TEXT("\nLeft / Right     E or X   Confirm     RMB or B   Close");
			if (Time<NoticeEnd && !Notice.IsEmpty()) Line+=TEXT("\n")+Notice;
			Display(Line,Riding>=0 && Seat==-1);
			return Riding>=0 || NearGate>=0 || Machine.IsValid() || !Line.IsEmpty();
		}
	};
	TMap<TWeakObjectPtr<AViceVersaPlayerCharacter>,FPaperAirTravel> AirTravel;

	bool OrderAtAirport(AViceVersaPlayerCharacter* Player,FKey Key)
	{
		if (auto* Flights=AirTravel.Find(Player); Flights && Flights->Input(Player,Key)) return true;
		auto* Order=AirportOrders.Find(Player);
		if (!Order || !Order->Find(Player)) return false;
		Order->Step(Player,Key);
		return true;
	}

	void TogglePaperPause(AViceVersaPlayerCharacter* Character)
	{
		APlayerController* Controller = Character ? Cast<APlayerController>(Character->GetController()) : nullptr;
		if (!Controller)
		{
			return;
		}

		if (IsPaperPauseOpen())
		{
			if (VVOptions::Dismiss()) return;
			ClosePaperPause(Controller);
			return;
		}

		OpenPaperPause(Controller, Character);
	}
}

void AViceVersaPlayerCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	// The project uses Enhanced Input and ships no legacy axis mappings, so the
	// BindAxis names below match no key until they are added to the local player.
	// This runs on every possession, so skip the add when W is already mapped.
	APlayerController* PlayerController = Cast<APlayerController>(Controller);
	UPlayerInput* Input = PlayerController ? PlayerController->PlayerInput : nullptr;
	bool bMapped = false;
	if (Input)
	{
		for (const FInputAxisKeyMapping& Mapping : Input->GetKeysForAxis(TEXT("MoveForward")))
		{
			bMapped = bMapped || Mapping.Key == EKeys::W;
		}
	}

	if (Input && !bMapped)
	{
		const FInputAxisKeyMapping Axes[] = {
			{TEXT("MoveForward"), EKeys::W, 1.0f},
			{TEXT("MoveForward"), EKeys::S, -1.0f},
			{TEXT("MoveRight"), EKeys::D, 1.0f},
			{TEXT("MoveRight"), EKeys::A, -1.0f},
			{TEXT("Turn"), EKeys::MouseX, 1.0f},
			{TEXT("LookUp"), EKeys::MouseY, -1.0f},
			{TEXT("Turn"), EKeys::Right, 1.0f},
			{TEXT("Turn"), EKeys::Left, -1.0f},
			// PlayerController.InputPitchScale is negative, so Up needs -1 to tilt the
			// camera up. The mouse keeps -1 on MouseY: mouse down already looks down.
			{TEXT("LookUp"), EKeys::Up, -1.0f},
			{TEXT("LookUp"), EKeys::Down, 1.0f},
		};
		for (const FInputAxisKeyMapping& Axis : Axes)
		{
			Input->AddAxisMapping(Axis);
		}

		Input->AddActionMapping(FInputActionKeyMapping(TEXT("Jump"), EKeys::SpaceBar));
		// false keeps the mappings added above; true would restore config defaults and drop them.
		Input->ForceRebuildingKeyMaps(false);

#if !UE_BUILD_SHIPPING
		UE_LOG(LogTemp, Log, TEXT("ViceVersa input: MoveForward has %d keys, Jump has %d keys"),
			Input->GetKeysForAxis(TEXT("MoveForward")).Num(),
			Input->GetKeysForAction(TEXT("Jump")).Num());
#endif
	}

	PlayerInputComponent->BindAxis(TEXT("MoveForward"), this, &AViceVersaPlayerCharacter::MoveForward);
	PlayerInputComponent->BindAxis(TEXT("MoveRight"), this, &AViceVersaPlayerCharacter::MoveRight);
	PlayerInputComponent->BindAxis(TEXT("Turn"), this, &AViceVersaPlayerCharacter::Turn);
	PlayerInputComponent->BindAxis(TEXT("LookUp"), this, &AViceVersaPlayerCharacter::LookUp);
	PlayerInputComponent->BindAction(TEXT("Jump"), IE_Pressed, this, &AViceVersaPlayerCharacter::BeginJump);
	PlayerInputComponent->BindAction(TEXT("Jump"), IE_Released, this, &AViceVersaPlayerCharacter::EndJump);

	// Escape opens the paper pause menu, and closes it again. bExecuteWhenPaused is
	// what lets the closing press through while the game is paused. A weak lambda
	// keeps this out of the header, so no rebuild of the class is needed.
	// P is the same toggle, so the menu can be opened when a test session eats
	// Escape (the editor uses it to stop PIE).
	for (const FKey& PauseKeyName : {EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right})
	{
		FInputKeyBinding PauseKey(FInputChord(PauseKeyName), IE_Pressed);
		PauseKey.bExecuteWhenPaused = true;
		PauseKey.KeyDelegate.GetDelegateForManualSet().BindWeakLambda(this,
			[WeakCharacter = TWeakObjectPtr<AViceVersaPlayerCharacter>(this),PauseKeyName]()
			{
				if (PauseKeyName==EKeys::P && TypingPhone(WeakCharacter.Get()))
				{
					PhoneKey(WeakCharacter.Get(),EKeys::P);
					return;
				}
				CloseWheel(WeakCharacter.Get(),false);
				TogglePaperPause(WeakCharacter.Get());
			});
		PlayerInputComponent->KeyBindings.Emplace(MoveTemp(PauseKey));
	}

	for (const FKey& Key : {EKeys::Q,EKeys::Gamepad_LeftShoulder})
	{
		FInputKeyBinding Release(FInputChord(Key), IE_Released);
		Release.bConsumeInput=false;
		Release.KeyDelegate.GetDelegateForManualSet().BindWeakLambda(this,[this,Key]()
		{
			const auto* Wheel=PaperWheels().Find(this);
			if (Wheel && Wheel->bOpen && Wheel->HeldKey==Key) CloseWheel(this,true);
		});
		PlayerInputComponent->KeyBindings.Emplace(MoveTemp(Release));
	}

	for (const FKey& Key : {EKeys::Tab, EKeys::Gamepad_DPad_Up, EKeys::LeftMouseButton,
		EKeys::Gamepad_LeftShoulder, EKeys::Gamepad_RightShoulder, EKeys::MouseScrollUp, EKeys::MouseScrollDown,
		EKeys::RightMouseButton, EKeys::Gamepad_FaceButton_Left, EKeys::Gamepad_FaceButton_Bottom, EKeys::Gamepad_FaceButton_Right,
		EKeys::Gamepad_DPad_Left, EKeys::Gamepad_DPad_Right, EKeys::Gamepad_DPad_Down, EKeys::Enter,
		EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right, EKeys::BackSpace, EKeys::Zero, EKeys::One,
		EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine,
		EKeys::A, EKeys::B, EKeys::C, EKeys::D, EKeys::E, EKeys::F, EKeys::G, EKeys::H, EKeys::I,
		EKeys::J, EKeys::K, EKeys::L, EKeys::M, EKeys::N, EKeys::O, EKeys::Q, EKeys::R, EKeys::S,
		EKeys::T, EKeys::U, EKeys::V, EKeys::W, EKeys::X, EKeys::Y, EKeys::Z,
		EKeys::SpaceBar, EKeys::Period, EKeys::Comma})
	{
		FInputKeyBinding Binding(FInputChord(Key), IE_Pressed);
		Binding.bConsumeInput = false;
		Binding.KeyDelegate.GetDelegateForManualSet().BindWeakLambda(this, [this, Key]()
		{
			if (const auto* Flights=AirTravel.Find(this); Flights && Flights->bPilot && Key!=EKeys::RightMouseButton &&
				Key!=EKeys::Gamepad_FaceButton_Right && Key!=EKeys::Gamepad_FaceButton_Left) return;
			if (Key==EKeys::B || Key==EKeys::F)
			{
				if (auto* Flights=AirTravel.Find(this); Flights && Flights->Auxiliary(this,Key)) return;
			}
			if (Key==EKeys::T || Key==EKeys::Gamepad_DPad_Down)
			{
				if (auto* Flights=AirTravel.Find(this); Flights && Flights->UseTray(this,Key)) return;
			}
			if (WheelUp(this)) WheelInput(this,Key);
			else if ((Key==EKeys::Q || Key==EKeys::Gamepad_LeftShoulder) && !TypingPhone(this)) OpenWheel(this,Key);
			else if (Key==EKeys::Gamepad_FaceButton_Left)
			{
				if (!OrderAtAirport(this,Key)) TryStore(this);
			}
			else if ((Key==EKeys::Right || Key==EKeys::Left || Key==EKeys::Gamepad_DPad_Left ||
				Key==EKeys::Gamepad_DPad_Right || Key==EKeys::RightMouseButton || Key==EKeys::Gamepad_FaceButton_Right)
				&& OrderAtAirport(this,Key)) return;
			else if (!InSea(this)) PhoneKey(this, Key);
		});
		PlayerInputComponent->KeyBindings.Emplace(MoveTemp(Binding));
	}

	// E takes the nearest car or leaves the one being driven. A raw key binding
	// keeps the key out of the legacy axis and action mapping list.
	FInputKeyBinding InteractKey(FInputChord(EKeys::E), IE_Pressed);
	InteractKey.bExecuteWhenPaused = false;
	InteractKey.KeyDelegate.GetDelegateForManualSet().BindWeakLambda(this,
		[WeakCharacter = TWeakObjectPtr<AViceVersaPlayerCharacter>(this)]()
		{
			if (AViceVersaPlayerCharacter* Character = WeakCharacter.Get())
			{
				if (!InSea(Character) && !WheelUp(Character) && !TypingPhone(Character)
					&& !OrderAtAirport(Character,EKeys::E) && !TryStore(Character)) Character->ToggleCar();
			}
		});
	PlayerInputComponent->KeyBindings.Emplace(MoveTemp(InteractKey));
}

void AViceVersaPlayerCharacter::BeginPlay()
{
	Super::BeginPlay();
	VVOptions::Start(this, FollowCamera);
	PaperSeas.Add(this).Bind(this,FollowCamera,CameraBoom);
	for (auto It = RetailSessions().CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	FPaperPhone& Session=RetailSessions().Add(this);
	ReadPhone(Session);
	LoadRetail(this,Session);
	AirportOrders.Add(this).Bind(this);
	AirTravel.Add(this).Bind(this);
	LoadWheel(this);
	for (TActorIterator<AViceVersaDayNightCycle> It(GetWorld()); It; ++It)
	{
		Session.Clock=*It;
		break;
	}
	if (UObject* Plan=LoadObject<UObject>(nullptr,TEXT("/Game/ViceVersa/Phone/DA_StarterPlan.DA_StarterPlan")))
	{
		if (const auto* Sim=FindFProperty<FIntProperty>(Plan->GetClass(),TEXT("SimUSD")))
			Session.SimUSD=FMath::Max(0,Sim->GetPropertyValue_InContainer(Plan));
		if (const auto* Rate=FindFProperty<FIntProperty>(Plan->GetClass(),TEXT("MonthlyUSD")))
			Session.Rate=FMath::Max(0,Rate->GetPropertyValue_InContainer(Plan));
		if (const auto* Term=FindFProperty<FIntProperty>(Plan->GetClass(),TEXT("TermDays")))
			Session.TermDays=FMath::Clamp(Term->GetPropertyValue_InContainer(Plan),1,365);
	}
	if (Session.Prefs.Remaining==-1) Session.Prefs.Remaining=30*SecondsPerDay;
	// PIE can detach the player controller before the world begins teardown.
	static const FDelegateHandle SaveOnExit = FWorldDelegates::OnWorldBeginTearDown.AddStatic(&SaveLineAtExit);
	static const FDelegateHandle SaveOnCleanup = FWorldDelegates::OnWorldCleanup.AddStatic(&SaveLineOnCleanup);

	// Keep the original proxy as a fallback if the cutout assets are unavailable.
	UStaticMesh* Card = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* Cutout = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/ViceVersa/Materials/M_VV_CoastKid.M_VV_CoastKid"));
	if (ensureMsgf(Card && Cutout, TEXT("Missing player cutout assets")))
	{
		Body->SetStaticMesh(Card);
		Body->SetMaterial(0, Cutout);
		Body->SetRelativeScale3D(FVector(1.84, 1.84, 1.0));
		Head->SetHiddenInGame(true);
	}

	// Tick must keep running while the menu holds the game paused, so a click can
	// close the menu and resume. Late in the frame, after the paused world.
	PrimaryActorTick.bTickEvenWhenPaused = true;

	// Retry Checkpoint has no checkpoint to go back to yet, so it starts as the
	// place this mission began. Level actors tagged Checkpoint replace it.
	SetPaperCheckpoint(GetActorLocation(), GetActorRotation());
	PaperCheckpointZones.Reset();
	for (AActor* Zone : TActorRange<AActor>(GetWorld()))
	{
		if (Zone && Zone->ActorHasTag(TEXT("Checkpoint")))
		{
			PaperCheckpointZones.Add(Zone);
		}
	}
	UE_LOG(LogTemp, Display, TEXT("ViceVersa pause: checkpoint at %s, %d checkpoint zone(s)"),
		*PaperCheckpointLocation.ToCompactString(), PaperCheckpointZones.Num());

	// A material instance created after the editor loaded the class leaves the
	// default object on the grid material, so resolve the path again at play time.
	if (Body && Body->GetMaterial(0) == UMaterial::GetDefaultMaterial(MD_Surface))
	{
		if (UMaterialInterface* SunMaterial = LoadObject<UMaterialInterface>(nullptr,
			TEXT("/Game/ViceVersa/Materials/MI_VV_Sun.MI_VV_Sun")))
		{
			Body->SetMaterial(0, SunMaterial);
		}
	}
}

namespace
{
	// A shut leaf blocks the player, so the push is read from two places: the walk
	// speed while the leaf still gives way, and the movement acceleration while
	// the player is pressed against it and the speed is already zero. PushGain and
	// PushForce turn those into degrees per second; Damping lets the leaf coast.
	constexpr float DoorPushDistance = 120.0f;
	constexpr float DoorPushSpeed = 35.0f;
	constexpr float DoorPushGain = 0.85f;
	constexpr float DoorPushForce = 0.12f;
	// A door that reaches its stop in about half a second reads as weight. The
	// old 320 turned the 95 degree front leaf in a third of a second, which looked
	// like a snap rather than a swing.
	constexpr float DoorMaxSpeed = 190.0f;
	constexpr float DoorDamping = 1.8f;

	// Nobody inside this radius of the leaf means the doorway is clear, so the
	// leaf falls shut again on its own.
	constexpr float DoorClearDistance = 200.0f;
	constexpr float DoorCloseAccel = 110.0f;

	// A leaf is not a physics body. It keeps an angle and an angular speed, so a
	// push carries it on and it settles at the end of its swing.
	struct FDoorSwing
	{
		float Angle = 0.0f;
		float Speed = 0.0f;
	};
}

void AViceVersaPlayerCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	TickWheel(this);

	// The menu buttons close the menu by removing their widget, so once the menu
	// was asked for, a missing menu means a click: resume and take the mouse away.
	if (bPaperPauseOpen && !IsPaperPauseOpen())
	{
		UE_LOG(LogTemp, Display, TEXT("ViceVersa pause: menu closed from a button"));
		ClosePaperPause(Cast<APlayerController>(GetController()));
	}
	if (UGameplayStatics::IsGamePaused(this))
	{
		return;
	}

	TickService(this,DeltaSeconds);
	auto* Flights=AirTravel.Find(this);
	const bool bFlightUI=Flights && IsLocallyControlled() && Flights->Step(this,DeltaSeconds,DriveThrottle,DriveSteer);
	if (auto* Order=AirportOrders.Find(this); Order && IsLocallyControlled())
	{
		if (!bFlightUI) Order->Step(this);
		else if (Order->Panel) Order->Clear();
	}
	const FPaperPhone* CurrentSession = RetailSessions().Find(this);
	if (!IsDriving() && !WheelUp(this) && !(CurrentSession && CurrentSession->bInView))
	{
		VVOptions::StickLook(Cast<APlayerController>(GetController()), DeltaSeconds);
	}

	FPaperSea* Sea=PaperSeas.Find(this);
	if (Sea && !(Flights && Flights->Riding>=0)) Sea->Step(DeltaSeconds,DriveThrottle,DriveSteer);

	// Driving: the car takes the input and moves, and the character rides in the
	// seat. The chase camera follows the car yaw through the control rotation.
	if (IsDriving())
	{
		if (auto* Wheel=PaperWheels().Find(this)) Wheel->ShowProp(this,FollowCamera,false);
		AViceVersaCar* Car = DrivenCar.Get();
		const FRotator CarRotation = Car->GetActorRotation();
		Car->SetDriveInput(DriveThrottle, DriveSteer, bDriveHandbrake);
		SetActorLocationAndRotation(Car->GetDriverSeatLocation(),
			FRotator(0.0f, CarRotation.Yaw, 0.0f), false, nullptr, ETeleportType::TeleportPhysics);
		if (AController* OwnController = GetController())
		{
			OwnController->SetControlRotation(FRotator(-8.0f, CarRotation.Yaw, 0.0f));
		}
		return;
	}

	StepPhone(this, DeltaSeconds);

	// Standing inside a zone tagged Checkpoint makes it the place Retry returns to.
	for (const TWeakObjectPtr<AActor>& Zone : PaperCheckpointZones)
	{
		if (Zone.IsValid() && Zone->GetComponentsBoundingBox(true).IsInsideOrOn(GetActorLocation()))
		{
			SetPaperCheckpoint(GetActorLocation(), GetActorRotation());
		}
	}

	if (Head->bHiddenInGame)
	{
		// Anchor the bottom of the camera-facing card at the capsule's feet.
		FVector Up = FollowCamera->GetUpVector();
		if (Sea && Sea->bWet)
			Up=FQuat(FollowCamera->GetForwardVector(),Sea->Pose).RotateVector(Up);
		const FVector Feet = GetActorLocation() - FVector::UpVector * GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		FVector Anchor=Feet+Up*86.;
		if (Sea && Sea->bWet)
		{
			// Float the chin above the painted waves without moving the collision capsule.
			const double FloatPose=FMath::SmoothStep(FPaperSea::Line-100.,FPaperSea::Line-40.,GetActorLocation().Z);
			Anchor=GetActorLocation()+FVector::UpVector*(68.*FloatPose)-FollowCamera->GetUpVector()*4.;
		}
		Body->SetWorldLocationAndRotation(Anchor,
			FRotationMatrix::MakeFromXY(Up, FVector::CrossProduct(FollowCamera->GetForwardVector(),-Up)).ToQuat());
		const FVector Velocity2D = GetVelocity();
		Body->SetCustomPrimitiveDataFloat(0, FMath::Clamp(float(Velocity2D.Size2D()) / 320.f, 0.f, 1.f));
		Body->SetCustomPrimitiveDataFloat(1, Sea && Sea->bWet ? (Sea->bDive?3.f:2.f) : (GetCharacterMovement()->IsFalling() ? 1.f:0.f));
		Body->SetCustomPrimitiveDataFloat(2, FMath::Clamp(float(Velocity2D.Dot(GetActorRightVector())) / 200.f, -1.f, 1.f));
	}
	// A shortened spring arm can fill the doorway with the cutout. Leave a
	// small gap between thresholds so a wall edge won't flicker the card.
	const float MinViewDepth = (Sea && Sea->bWet) ? (Body->IsVisible()?176.f:200.f) : (Body->IsVisible()?270.f:290.f);
	const bool bShowBody = !(Flights && Flights->bCamera) && FVector::DotProduct(GetActorLocation() - FollowCamera->GetComponentLocation(),
		FollowCamera->GetForwardVector()) >= MinViewDepth;
	if (auto* Wheel=PaperWheels().Find(this))
	{
		const auto* Phone=RetailSessions().Find(this);
		Wheel->ShowProp(this,FollowCamera,bShowBody && !(Sea && Sea->bWet) && !(Phone && Phone->bInView));
	}
	if (Body->IsVisible() != bShowBody)
	{
		Body->SetVisibility(bShowBody);
		Head->SetVisibility(bShowBody);
	}

	// Doors swing on their own. Every door panel carries a DoorHome tag with its
	// shut pose, so the swing is a pure function of how close the player stands:
	// no saved state, and a door is always shut again once the player walks off.
	UWorld* World = GetWorld();
	if (World == nullptr)
	{
		return;
	}

	// The door panels are collected once per world. A full actor scan every frame
	// walks every component in the level, and the level gains no doors while the
	// player is running around.
	// A new Play session can hand out the same world address, so an equal pointer
	// is not proof that the cached panels are alive. A dead entry means the level
	// was restarted, and the list is rebuilt.
	static TWeakObjectPtr<UWorld> CachedWorld;
	static TArray<TWeakObjectPtr<UStaticMeshComponent>> DoorPanels;
	bool bRebuildDoors = CachedWorld.Get() != World;
	for (int32 Index = 0; !bRebuildDoors && Index < DoorPanels.Num(); ++Index)
	{
		bRebuildDoors = !DoorPanels[Index].IsValid();
	}
	if (bRebuildDoors)
	{
		CachedWorld = World;
		DoorPanels.Reset();
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			AActor* Placed = *It;
			if (Placed == nullptr)
			{
				continue;
			}

			for (UActorComponent* Component : Placed->GetComponents())
			{
				UStaticMeshComponent* Panel = Cast<UStaticMeshComponent>(Component);
				if (Panel == nullptr)
				{
					continue;
				}

				for (const FName& Tag : Panel->ComponentTags)
				{
					if (Tag.ToString().StartsWith(TEXT("DoorHome=")))
					{
						DoorPanels.Add(Panel);
						break;
					}
				}
			}
		}

		UE_LOG(LogTemp, Display, TEXT("ViceVersa doors: %d door panels found"), DoorPanels.Num());
	}

	const FVector Player = GetActorLocation();
	const FVector Walk(GetVelocity().X, GetVelocity().Y, 0.0f);

	static TMap<TWeakObjectPtr<UStaticMeshComponent>, FDoorSwing> DoorSwings;

	for (const TWeakObjectPtr<UStaticMeshComponent>& WeakDoor : DoorPanels)
	{
		UStaticMeshComponent* Door = WeakDoor.Get();
		AActor* House = Door ? Door->GetOwner() : nullptr;
		if (House == nullptr)
		{
			continue;
		}

		FString Pose;
		for (const FName& Tag : Door->ComponentTags)
		{
			const FString Text = Tag.ToString();
			if (Text.StartsWith(TEXT("DoorHome=")))
			{
				Pose = Text.RightChop(9);
			}
		}
		if (Pose.IsEmpty())
		{
			continue;
		}

		TArray<FString> Fields;
		Pose.ParseIntoArray(Fields, TEXT(","), true);
		if (Fields.Num() < 5)
		{
			continue;
		}

		const FVector Home(FCString::Atof(*Fields[0]), FCString::Atof(*Fields[1]), FCString::Atof(*Fields[2]));
		const float HomeYaw = House->GetActorRotation().Yaw + FCString::Atof(*Fields[3]);
		const float Swing = FCString::Atof(*Fields[4]);
		const float HingeEnd = Fields.Num() > 5 ? FCString::Atof(*Fields[5]) : 1.0f;

		// The panel is a flat box: its wide axis is the door leaf, and the tag says
		// which end of that axis holds the hinge.
		const FVector Scale = Door->GetRelativeScale3D();
		const bool bWidthOnY = FMath::Abs(Scale.Y) >= FMath::Abs(Scale.X);
		const float HalfWidth = 50.0f * FMath::Abs(bWidthOnY ? Scale.Y : Scale.X);
		const FVector WidthAxis = bWidthOnY ? FVector(0.0f, 1.0f, 0.0f) : FVector(1.0f, 0.0f, 0.0f);

		const FVector HomeWorld = House->GetActorTransform().TransformPosition(Home);
		const FVector Hinge = HomeWorld
			+ FRotator(0.0f, HomeYaw, 0.0f).RotateVector(WidthAxis * (HalfWidth * HingeEnd));

		// A leaf moves only while the player walks into it. Standing still beside
		// it, or walking past, leaves it shut. Once the player is clear of the
		// doorway the leaf swings shut again.
		const FVector ToDoor = HomeWorld - Player;
		const float Distance = ToDoor.Size2D();
		const FVector Toward = Distance > 1.0f ? ToDoor / Distance : FVector::ZeroVector;
		const float WalkIn = FVector::DotProduct(Walk, Toward);
		const float AccelIn = FVector::DotProduct(GetCharacterMovement()->GetCurrentAcceleration(), Toward);

		FDoorSwing& SwingState = DoorSwings.FindOrAdd(WeakDoor);
		if (Distance < DoorPushDistance)
		{
			float Push = WalkIn > DoorPushSpeed ? WalkIn * DoorPushGain : 0.0f;
			if (AccelIn > 400.0f)
			{
				Push = FMath::Max(Push, AccelIn * DoorPushForce);
			}
			if (Push > 0.0f)
			{
				SwingState.Speed = FMath::Min(FMath::Max(SwingState.Speed, Push), DoorMaxSpeed);
			}
		}
		else if (Distance > DoorClearDistance)
		{
			SwingState.Speed = FMath::Max(SwingState.Speed - DoorCloseAccel * DeltaSeconds, -DoorMaxSpeed);
		}

		SwingState.Speed *= FMath::Exp(-DoorDamping * DeltaSeconds);
		SwingState.Angle = FMath::Clamp(SwingState.Angle + SwingState.Speed * DeltaSeconds,
			0.0f, FMath::Abs(Swing));
		if (SwingState.Angle <= 0.0f || SwingState.Angle >= FMath::Abs(Swing))
		{
			SwingState.Speed = 0.0f;
		}

		const float Angle = FMath::Sign(Swing) * SwingState.Angle;
		const FVector Offset = FRotator(0.0f, Angle, 0.0f).RotateVector(HomeWorld - Hinge);
		Door->SetWorldLocationAndRotation(Hinge + Offset, FRotator(0.0f, HomeYaw + Angle, 0.0f),
			false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void AViceVersaPlayerCharacter::MoveForward(float Value)
{
	if (TypingPhone(this)) return;
	DriveThrottle = Value;
	if (IsDriving())
	{
		return;
	}

	if (Controller && Value != 0.0f)
	{
		const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
		AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::X), Value);
	}
}

void AViceVersaPlayerCharacter::MoveRight(float Value)
{
	if (TypingPhone(this)) return;
	DriveSteer = Value;
	if (IsDriving())
	{
		return;
	}

	if (Controller && Value != 0.0f)
	{
		const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
		AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::Y), Value);
	}
}

void AViceVersaPlayerCharacter::Turn(float Value)
{
	const FPaperPhone* Phone = RetailSessions().Find(this);
	if (Phone && Phone->bInView) return;
	if (auto* Flight=AirTravel.Find(this); Flight && Flight->bPilot) return;
	if (!WheelUp(this)) AddControllerYawInput(Value * VVOptions::LookScale(false));
}

void AViceVersaPlayerCharacter::LookUp(float Value)
{
	const FPaperPhone* Phone = RetailSessions().Find(this);
	if (Phone && Phone->bInView) return;
	if (auto* Flight=AirTravel.Find(this); Flight && Flight->bPilot) return;
	if (!WheelUp(this)) AddControllerPitchInput(Value * VVOptions::LookScale(true));
}

void AViceVersaPlayerCharacter::OpenGameSettings()
{
	if (IsPaperPauseOpen())
	{
		VVOptions::Show(Cast<APlayerController>(GetController()), PaperPauseWidget.Get());
	}
}

void AViceVersaPlayerCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (auto* Flights=AirTravel.Find(this))
	{
		Flights->Clear();
		AirTravel.Remove(this);
	}
	if (auto* Order=AirportOrders.Find(this))
	{
		Order->Clear();
		AirportOrders.Remove(this);
	}
	if (auto* Sea=PaperSeas.Find(this))
	{
		Sea->Stop();
		if (Sea->Reef.IsValid()) Sea->Reef->Destroy();
		PaperSeas.Remove(this);
	}
	VVOptions::End(this);
	// Release session-owned containers while their pawn and module are still live.
	PaperWheels().Remove(this);
	RetailSessions().Remove(this);
	Super::EndPlay(EndPlayReason);
}

void AViceVersaPlayerCharacter::BeginJump()
{
	if (InSea(this) || TypingPhone(this) || WheelUp(this)) return;
	if (IsDriving())
	{
		bDriveHandbrake = true;
		return;
	}

	Jump();
}

void AViceVersaPlayerCharacter::EndJump()
{
	if (IsDriving())
	{
		bDriveHandbrake = false;
		return;
	}

	StopJumping();
}

void AViceVersaPlayerCharacter::RetryFromPaperPause()
{
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		ClosePaperPause(PC);
	}

	// Retry moves the character, so leave the car first or the next tick would
	// pull the character back to the seat.
	if (IsDriving())
	{
		ExitCar();
	}

	if (!bPaperCheckpointSet)
	{
		return;
	}

	TeleportTo(PaperCheckpointLocation, PaperCheckpointRotation, false, true);
	GetCharacterMovement()->StopMovementImmediately();
	UE_LOG(LogTemp, Display, TEXT("ViceVersa pause: retry to checkpoint %s"),
		*PaperCheckpointLocation.ToCompactString());
}

void AViceVersaPlayerCharacter::RestartFromPaperPause()
{
	UE_LOG(LogTemp, Display, TEXT("ViceVersa pause: restart mission"));

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		ClosePaperPause(PC);
	}

	if (IsDriving())
	{
		ExitCar();
	}

	// The loading card needs the full package path, without PIE's instance prefix.
	const FString MapPath = UWorld::RemovePIEPrefix(FSoftObjectPath(GetWorld()).GetLongPackageName());
	UGameInstance* GameInstance = GetGameInstance();
	UViceVersaLoadingSubsystem* Loading = GameInstance
		? GameInstance->GetSubsystem<UViceVersaLoadingSubsystem>() : nullptr;
	if (Loading)
	{
		Loading->TravelToMap(MapPath);
		return;
	}

	UGameplayStatics::OpenLevel(this, FName(*MapPath));
}

void AViceVersaPlayerCharacter::ToggleCar()
{
	if (IsDriving())
	{
		ExitCar();
		return;
	}

	UWorld* World = GetWorld();
	if (World == nullptr)
	{
		return;
	}

	// Nearest free car first. AViceVersaCar::Enter is the only owner of the rule
	// that town traffic cannot be taken, so try each car in turn until one accepts.
	TArray<AViceVersaCar*> Cars;
	const FVector Player = GetActorLocation();
	const float RangeSquared = FMath::Square(300.0f);
	for (TActorIterator<AViceVersaCar> It(World); It; ++It)
	{
		AViceVersaCar* Car = *It;
		if (Car != nullptr && !Car->IsDriven() &&
			FVector::DistSquared2D(Player, Car->GetActorLocation()) <= RangeSquared)
		{
			Cars.Add(Car);
		}
	}

	if (Cars.Num() == 0)
	{
		UE_LOG(LogTemp, Display, TEXT("ViceVersa car: none within 300 cm"));
		return;
	}

	Cars.Sort([&Player](const AViceVersaCar& A, const AViceVersaCar& B)
	{
		return FVector::DistSquared2D(Player, A.GetActorLocation()) <
			FVector::DistSquared2D(Player, B.GetActorLocation());
	});

	for (AViceVersaCar* Car : Cars)
	{
		EnterCar(Car);
		if (IsDriving())
		{
			return;
		}
	}
}

void AViceVersaPlayerCharacter::EnterCar(AViceVersaCar* Car)
{
	if (Car == nullptr || Car->IsDriven())
	{
		return;
	}

	// The car decides first. A route car refuses the seat and sets no driver, so
	// the character must not hide its body or stop moving before that answer.
	Car->Enter(this);
	if (!Car->IsDriven())
	{
		return;
	}

	if (FPaperPhone* Phone = RetailSessions().Find(this))
	{
		StowPhone(this, *Phone);
	}
	DrivenCar = Car;
	DriveThrottle = 0.0f;
	DriveSteer = 0.0f;
	bDriveHandbrake = false;

	GetCharacterMovement()->StopMovementImmediately();
	GetCharacterMovement()->DisableMovement();
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetVisibility(false);
	Head->SetVisibility(false);

	// The camera moves back and up for a chase view.
	if (CameraBoom)
	{
		CameraBoom->TargetArmLength = 780.0f;
		CameraBoom->SocketOffset = FVector(0.0f, 0.0f, 120.0f);
	}

	if (AController* OwnController = GetController())
	{
		OwnController->SetControlRotation(FRotator(-8.0f, Car->GetActorRotation().Yaw, 0.0f));
	}

	UE_LOG(LogTemp, Display, TEXT("ViceVersa car: entered %s"), *Car->GetActorNameOrLabel());
}

void AViceVersaPlayerCharacter::ExitCar()
{
	AViceVersaCar* Car = DrivenCar.Get();
	if (Car == nullptr)
	{
		return;
	}

	const FVector CarLocation = Car->GetActorLocation();
	const FRotator CarRotation = Car->GetActorRotation();
	const FVector Left = -Car->GetActorRightVector();
	const FVector Back = -Car->GetActorForwardVector();

	// Left door first, then the right door, then the back, so a wall beside the
	// car does not put the player inside it.
	const FVector Candidates[] = {
		CarLocation + Left * 210.0f,
		CarLocation - Left * 210.0f,
		CarLocation + Back * 300.0f
	};

	FCollisionQueryParams Params(FName(TEXT("ViceVersaCarExit")), false, this);
	Params.AddIgnoredActor(Car);
	const FCollisionShape Capsule = FCollisionShape::MakeCapsule(
		GetCapsuleComponent()->GetScaledCapsuleRadius() * 0.9f,
		GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 0.85f);

	FVector Spot = Candidates[0];
	for (const FVector& Candidate : Candidates)
	{
		const FVector Test = Candidate + FVector(0.0f, 0.0f, 100.0f);
		if (!GetWorld()->OverlapBlockingTestByChannel(Test, FQuat::Identity, ECC_Pawn, Capsule, Params))
		{
			Spot = Candidate;
			break;
		}
	}

	FHitResult Ground;
	if (GetWorld()->LineTraceSingleByChannel(Ground, Spot + FVector(0.0f, 0.0f, 250.0f),
		Spot - FVector(0.0f, 0.0f, 400.0f), ECC_Visibility, Params))
	{
		Spot.Z = Ground.ImpactPoint.Z + GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0f;
	}
	else
	{
		Spot.Z = CarLocation.Z + 120.0f;
	}

	Car->Exit();
	DrivenCar.Reset();
	DriveThrottle = 0.0f;
	DriveSteer = 0.0f;
	bDriveHandbrake = false;

	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Body->SetVisibility(true);
	Head->SetVisibility(true);

	if (CameraBoom)
	{
		CameraBoom->TargetArmLength = 420.0f;
		CameraBoom->SocketOffset = FVector(0.0f, 45.0f, 65.0f);
	}

	TeleportTo(Spot, FRotator(0.0f, CarRotation.Yaw, 0.0f), false, true);
	UE_LOG(LogTemp, Display, TEXT("ViceVersa car: left %s at %s"), *Car->GetActorNameOrLabel(), *Spot.ToCompactString());
}
