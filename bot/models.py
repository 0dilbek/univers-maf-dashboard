from django.db import models


class User(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.BigIntegerField()
    full_name = models.CharField(max_length=100, default="", null=True, blank=True)
    is_bot = models.BooleanField(default=False)
    mention = models.TextField()

    class Meta:
        db_table = "user"
        managed = False

    def __str__(self):
        return self.full_name or str(self.user_id)


class BlockedUser(models.Model):
    user = models.ForeignKey(User, related_name="blocked_users", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "blocked_user"
        managed = False

    def __str__(self):
        return f"Blocked: {self.user}"


class Profile(models.Model):
    user = models.OneToOneField(User, related_name="profile", on_delete=models.CASCADE)
    dollar = models.BigIntegerField(default=0)
    diamond = models.BigIntegerField(default=0)
    himoya = models.IntegerField(default=0)
    hujjat = models.IntegerField(default=0)
    qotildan_himoya = models.IntegerField(default=0)
    osishdan_himoya = models.IntegerField(default=0)
    miltiq = models.IntegerField(default=0)
    doridan_himoya = models.IntegerField(default=0)
    maska = models.IntegerField(default=0)
    wins = models.BigIntegerField(default=0)
    slip_himoya = models.IntegerField(default=0)
    geroy_himoya = models.IntegerField(default=0)
    games_count = models.BigIntegerField(default=0)
    on_himoya = models.BooleanField(default=True)
    on_hujjat = models.BooleanField(default=True)
    on_qotildan_himoya = models.BooleanField(default=True)
    on_osishdan_himoya = models.BooleanField(default=True)
    on_miltiq = models.BooleanField(default=True)
    on_doridan_himoya = models.BooleanField(default=True)
    on_maska = models.BooleanField(default=True)
    on_slip_himoya = models.BooleanField(default=True)
    on_geroy_himoya = models.BooleanField(default=True)

    class Meta:
        db_table = "profile"
        managed = False

    def __str__(self):
        return f"Profile: {self.user}"


class WalletEntry(models.Model):
    user = models.ForeignKey(User, related_name="wallet_entries", on_delete=models.CASCADE)
    currency = models.CharField(max_length=8)
    direction = models.CharField(max_length=3)
    amount = models.BigIntegerField()
    balance_after = models.BigIntegerField()
    kind = models.CharField(max_length=32)
    title = models.CharField(max_length=80)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "wallet_entries"
        managed = False

    def __str__(self):
        return f"{self.direction} {self.amount} {self.currency}"


class ActiveRole(models.Model):
    profile = models.ForeignKey(Profile, related_name="active_roles", on_delete=models.CASCADE)
    role = models.CharField(max_length=50)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "activerole"
        managed = False

    def __str__(self):
        return f"{self.role} - {self.profile}"


class ChangeDiamondGiveAway(models.Model):
    id = models.BigAutoField(primary_key=True)
    creator = models.ForeignKey(User, related_name="change_giveaways", on_delete=models.CASCADE)
    chat_id = models.BigIntegerField()
    message_id = models.BigIntegerField()
    amount = models.BigIntegerField()
    collected_users = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "changediamondgiveaway"
        managed = False


class OpenSandiqs(models.Model):
    user = models.ForeignKey(User, related_name="open_sandiqs", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    sandiq_type = models.CharField(max_length=20, default="mega")

    class Meta:
        db_table = "opensandiqs"
        managed = False


class XCoinWallet(models.Model):
    user = models.ForeignKey(User, related_name="xcoin_wallet", on_delete=models.CASCADE)
    xcoin = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "xcoinwallet"
        managed = False

    def __str__(self):
        return f"XCoin: {self.user} - {self.xcoin}"


class XCoinPrice(models.Model):
    price = models.BigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "xcoinprice"
        managed = False


class ShopPrice(models.Model):
    id = models.BigAutoField(primary_key=True)
    key = models.CharField(max_length=100, unique=True)
    label = models.CharField(max_length=150)
    category = models.CharField(max_length=100)
    price = models.BigIntegerField()
    currency = models.CharField(max_length=30)
    sort_order = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "shop_prices"
        managed = False

    def __str__(self):
        return f"{self.label}: {self.price} {self.currency}"


class BotErrorLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    exception_type = models.CharField(max_length=150)
    message = models.TextField()
    short_message = models.CharField(max_length=500, default="", blank=True)

    update_id = models.BigIntegerField(null=True, blank=True)
    update_type = models.CharField(max_length=50, null=True, blank=True)

    chat_id = models.BigIntegerField(null=True, blank=True)
    chat_type = models.CharField(max_length=50, null=True, blank=True)
    chat_title = models.CharField(max_length=255, null=True, blank=True)

    user_id = models.BigIntegerField(null=True, blank=True)
    username = models.CharField(max_length=255, null=True, blank=True)
    user_full_name = models.CharField(max_length=255, null=True, blank=True)

    function = models.CharField(max_length=255, null=True, blank=True)
    file = models.TextField(null=True, blank=True)
    line = models.IntegerField(null=True, blank=True)
    code = models.TextField(null=True, blank=True)

    request_text = models.TextField(null=True, blank=True)
    callback_data = models.TextField(null=True, blank=True)
    request_summary = models.TextField(null=True, blank=True)
    request_info = models.TextField(null=True, blank=True)
    traceback = models.TextField()
    update_json = models.JSONField(null=True, blank=True)
    update_repr = models.TextField(null=True, blank=True)

    is_resolved = models.BooleanField(default=False)
    note = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bot_error_logs"
        managed = False
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.exception_type} #{self.id}"


class Transfer(models.Model):
    id = models.BigAutoField(primary_key=True)
    from_user = models.ForeignKey(User, related_name="transfers_from", on_delete=models.CASCADE)
    to_user = models.ForeignKey(User, related_name="transfers_to", on_delete=models.CASCADE)
    chat_id = models.BigIntegerField(null=True, blank=True)
    amount = models.BigIntegerField()
    type = models.CharField(max_length=50)  # "diamond", "dollar"
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "transfers"
        managed = False

    def __str__(self):
        return f"{self.from_user} → {self.to_user}: {self.amount} {self.type}"


class DiamondBuyStars(models.Model):
    user_id = models.BigIntegerField(unique=True)
    amount = models.IntegerField()
    stars = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "diamondbuystars"
        managed = False

    def __str__(self):
        return f"User {self.user_id}: {self.amount} 💎 = {self.stars} ⭐"


class TransferPrice(models.Model):
    """Transferdagi savdo narxini keshlaydigan model (managed=True — Django boshqaradi)"""
    transfer = models.OneToOneField(Transfer, related_name="cached_price", on_delete=models.CASCADE)
    price = models.BigIntegerField()  # so'mdagi narx
    is_manual = models.BooleanField(default=False)  # qo'lda tahrirlangan
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "transfer_price"

    def __str__(self):
        return f"Transfer #{self.transfer_id}: {self.price:,} so'm"


class VipUser(models.Model):
    user = models.OneToOneField(User, related_name="vip", on_delete=models.CASCADE)
    tier = models.CharField(max_length=10, default="plus")
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vipuser"
        managed = False

    def __str__(self):
        return f"VIP: {self.user}"


class VipUserStatus(models.Model):
    vip_user = models.ForeignKey(VipUser, related_name="vip_user_status", on_delete=models.CASCADE)
    status = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vipuserstatus"
        managed = False


class Para(models.Model):
    user1 = models.ForeignKey(User, related_name="paralar1", on_delete=models.CASCADE)
    user2 = models.ForeignKey(User, related_name="paralar2", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "paralar"
        managed = False

    def __str__(self):
        return f"{self.user1} & {self.user2}"


class Geroy(models.Model):
    user = models.ForeignKey(User, related_name="geroy", on_delete=models.CASCADE)
    name = models.CharField(max_length=70)
    patron = models.IntegerField(default=10)
    level = models.IntegerField(default=1)
    himoya = models.IntegerField(default=0)
    ball = models.IntegerField(default=0)

    class Meta:
        db_table = "geroys"
        managed = False

    def __str__(self):
        return f"{self.name} (lv.{self.level}) — {self.user}"

    @property
    def min_dmg(self):
        return 40 + (self.level - 1) * 7

    @property
    def max_dmg(self):
        return 40 + self.level * 7

    @property
    def is_max_dmg(self):
        return self.min_dmg >= 100

    @property
    def max_himoya(self):
        return int(10 * (self.level / 1.2))

    @property
    def next_level_balls(self):
        return 1100 * self.level

    @property
    def progress_percent(self):
        needed = 1100 * self.level
        prev = 1100 * (self.level - 1)
        if needed == prev:
            return 100
        return min(100, int((self.ball - prev) / (needed - prev) * 100))


class GeroyMarket(models.Model):
    user = models.ForeignKey(User, related_name="geroy_market", on_delete=models.CASCADE)
    geroy = models.ForeignKey(Geroy, related_name="in_geroy_market", on_delete=models.CASCADE)
    price = models.BigIntegerField()
    is_sold = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "geroymarket"
        managed = False


class GeroyStatus(models.Model):
    geroy = models.ForeignKey(Geroy, related_name="geroy_status", on_delete=models.CASCADE)
    status = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "geroystatus"
        managed = False


class StatusesList(models.Model):
    emoji_id = models.CharField(max_length=30)
    type = models.IntegerField(default=1)
    price = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "statuseslist"
        managed = False


class Giveaway(models.Model):
    id = models.BigAutoField(primary_key=True)
    creator = models.ForeignKey(User, related_name="giveaways", on_delete=models.CASCADE)
    chat_id = models.BigIntegerField()
    message_id = models.BigIntegerField()
    total_amount = models.BigIntegerField()
    remaining_amount = models.BigIntegerField()
    collected_users = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "giveaway"
        managed = False

    def __str__(self):
        return f"Giveaway #{self.id} by {self.creator}"

    @property
    def distributed_amount(self):
        return self.total_amount - self.remaining_amount

    @property
    def collected_count(self):
        return len(self.collected_users) if self.collected_users else 0


class Game(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat = models.ForeignKey('Chat', related_name="games", on_delete=models.CASCADE)
    creator = models.ForeignKey(User, related_name="created_games", on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    message_id = models.BigIntegerField()
    phase = models.CharField(max_length=10, default="waiting")  # waiting / night / day / end
    mode = models.CharField(max_length=64, default="classic")
    bot_id = models.BigIntegerField(null=True)

    class Meta:
        db_table = "game"
        managed = False

    def __str__(self):
        return f"Game #{self.id} ({self.phase})"


class GamePlayer(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(User, related_name="game_players", on_delete=models.CASCADE)
    game = models.ForeignKey(Game, related_name="players", on_delete=models.CASCADE)
    role = models.CharField(max_length=70)
    is_alive = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now=True)
    deaded_at = models.DateTimeField(auto_now=True)
    is_sayed_last_word = models.BooleanField(default=False)
    can_heal_self = models.BooleanField(default=True)
    can_protection_self = models.BooleanField(default=True)
    can_document_self = models.BooleanField(default=True)
    can_investigate_self = models.BooleanField(default=True)
    can_osishdan_himoya = models.BooleanField(default=True)
    can_osishdan_himoya_adv = models.BooleanField(default=True)
    can_slip_himoya = models.BooleanField(default=True)
    is_sleep = models.BooleanField(default=False)
    is_osilmas = models.BooleanField(default=False)
    osildi = models.BooleanField(default=False)
    missed_nights = models.BigIntegerField(default=0)
    should_choose_card = models.BooleanField(default=False)
    is_really_winner = models.BooleanField(default=False)
    last_visited_user_id = models.BigIntegerField(null=True)
    maxsus_raqam = models.BigIntegerField(null=True)
    win = models.BooleanField(default=False)
    is_actioned = models.BooleanField(default=False)
    life = models.IntegerField(default=100)
    team = models.CharField(max_length=20, null=True)
    ball = models.IntegerField(default=0)

    class Meta:
        db_table = "gameplayer"
        managed = False

    def __str__(self):
        return f"{self.user} — {self.role}"


class GamePhase(models.Model):
    id = models.BigAutoField(primary_key=True)
    game = models.ForeignKey(Game, related_name="phases", on_delete=models.CASCADE)
    phase_type = models.CharField(max_length=10)  # day / night
    number = models.BigIntegerField()
    started_at = models.DateTimeField(auto_now_add=True)
    is_end = models.BooleanField(default=False)

    class Meta:
        db_table = "gamephase"
        managed = False

    def __str__(self):
        return f"Phase {self.phase_type} #{self.number} (Game #{self.game_id})"


class Vote(models.Model):
    id = models.BigAutoField(primary_key=True)
    phase = models.ForeignKey(GamePhase, related_name="votes", on_delete=models.CASCADE)
    voter = models.ForeignKey(GamePlayer, related_name="votes_given", on_delete=models.CASCADE)
    target = models.ForeignKey(GamePlayer, related_name="votes_received", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vote"
        managed = False


class Action(models.Model):
    id = models.BigAutoField(primary_key=True)
    phase = models.ForeignKey(GamePhase, related_name="actions", on_delete=models.CASCADE)
    actor = models.ForeignKey(GamePlayer, related_name="actions_made", on_delete=models.CASCADE)
    target = models.ForeignKey(GamePlayer, related_name="actions_received", on_delete=models.CASCADE)
    action_type = models.CharField(max_length=20)  # kill, heal, investigate
    result = models.CharField(max_length=100, null=True)
    with_miltiq = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "action"
        managed = False


class PlayersGameBall(models.Model):
    player = models.ForeignKey(GamePlayer, related_name="player_game_ball", on_delete=models.CASCADE)
    game = models.ForeignKey(Game, related_name="players_ball", on_delete=models.CASCADE)
    ball = models.IntegerField(default=0)

    class Meta:
        db_table = "playersgameball"
        managed = False


class GazabdorPick(models.Model):
    actor = models.ForeignKey(GamePlayer, related_name="gazabdor_actions", on_delete=models.CASCADE)
    target = models.ForeignKey(GamePlayer, related_name="gazabdor_targets_back", on_delete=models.CASCADE)
    phase = models.ForeignKey(GamePhase, related_name="gazabdor_picks", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "gazabdorpick"
        managed = False
        unique_together = (("actor", "target", "phase"),)


class VoteLike(models.Model):
    id = models.BigAutoField(primary_key=True)
    phase = models.ForeignKey(GamePhase, related_name="vote_likes", on_delete=models.CASCADE)
    target = models.ForeignKey(GamePlayer, related_name="vote_target_likes", on_delete=models.CASCADE)
    voter = models.ForeignKey(GamePlayer, related_name="voted_likes", on_delete=models.CASCADE)
    is_like = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "votelike"
        managed = False


class GiveTopChat(models.Model):
    chat = models.ForeignKey('Chat', related_name="givetops", on_delete=models.CASCADE)
    gived_at = models.DateTimeField(auto_now_add=True)
    give_type = models.CharField(max_length=3)  # 1, 7, 30, 365

    class Meta:
        db_table = "givetopchat"
        managed = False


class GeroyAction(models.Model):
    id = models.BigAutoField(primary_key=True)
    geroy = models.ForeignKey(Geroy, related_name="actions", on_delete=models.CASCADE)
    action_type = models.CharField(max_length=20)  # attack, shield, skip
    target_user = models.ForeignKey(User, related_name="geroy_actions", on_delete=models.CASCADE, null=True, blank=True)
    phase = models.ForeignKey(GamePhase, related_name="geroy_actions", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "geroyaction"
        managed = False


class Chat(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField()
    title = models.CharField(max_length=255)
    type = models.CharField(max_length=50)  # group / supergroup
    created_at = models.DateTimeField(auto_now_add=True)
    invite_link = models.CharField(max_length=500, default="")

    class Meta:
        db_table = "chat"
        managed = False

    def __str__(self):
        return self.title


class GroupIncome(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField()
    user_id = models.BigIntegerField()
    amount = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "group_incomes"
        managed = False

    def __str__(self):
        return f"Income {self.amount} by User {self.user_id} in Chat {self.chat_id}"


class VipChats(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(unique=True)
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vipchats"
        managed = False

    def __str__(self):
        return f"VIP Chat: {self.chat_id}"


class GameSetTime(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(unique=True)
    day_time = models.BigIntegerField(default=45)
    night_time = models.BigIntegerField(default=45)
    vote_time = models.BigIntegerField(default=30)
    like_time = models.BigIntegerField(default=30)
    word_time = models.BigIntegerField(default=30)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "game_sets_time"
        managed = False


class GameModeSet(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    mode_name = models.CharField(max_length=20, default="classic")

    class Meta:
        db_table = "gamemodeset"
        managed = False


class GameSetListRoles(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    blacklist = models.TextField(default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "gamesetlistroles"
        managed = False

    def get_blacklist(self):
        return [role for role in self.blacklist.split(",") if role]


class GameSetPermissions(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    anonim_ovoz_berish = models.BooleanField(default=False)
    leave_qilish = models.BooleanField(default=True)
    last_word_say = models.BooleanField(default=True)
    frendly_fire = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "gamesetpermissions"
        managed = False


class GameSetWeapons(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    himoya = models.BooleanField(default=True)
    hujjat = models.BooleanField(default=True)
    qotildan_himoya = models.BooleanField(default=True)
    ovozdan_himoya = models.BooleanField(default=True)
    miltiq = models.BooleanField(default=True)
    doridan_himoya = models.BooleanField(default=True)
    slip_himoya = models.BooleanField(default=True)
    maska = models.BooleanField(default=True)
    geroy = models.BooleanField(default=True)
    active_role = models.BooleanField(default=True)
    pichoq = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "gamesetweapons"
        managed = False


class GroupBalance(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    balance = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
    last_reset_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "groupbalance"
        managed = False


class GroupGiveSet(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    diamond = models.BigIntegerField(default=0)
    dollar = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "groupgiveset"
        managed = False


class GroupMoreSet(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    mafning_ovozi = models.BooleanField(default=True)
    adv_view = models.BooleanField(default=True)
    max_players = models.BigIntegerField(default=30)
    rollarni_guruhlash = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "groupmoreset"
        managed = False


class CommandPermissionsChat(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    start_cmd = models.CharField(max_length=10)
    stop_cmd = models.CharField(max_length=10)
    game_cmd = models.CharField(max_length=10)
    top1_cmd = models.CharField(max_length=10)
    top7_cmd = models.CharField(max_length=10)
    top30_cmd = models.CharField(max_length=10)
    gtop1_cmd = models.CharField(max_length=10)
    gtop7_cmd = models.CharField(max_length=10)
    gtop30_cmd = models.CharField(max_length=10)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "commandpermissionschat"
        managed = False


class WriteGroupPermis(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    night = models.CharField(max_length=20, default="alive")
    day = models.CharField(max_length=20, default="alive")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "writegrouppermis"
        managed = False


class GamingOnChat(models.Model):
    chat_id = models.BigIntegerField()
    can_gaming = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    bot_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        db_table = "gamingonchat"
        managed = False


class BlockGrousp(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "blockgrousp"
        managed = False


class NickList(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(unique=True)
    name = models.CharField(max_length=50)

    class Meta:
        db_table = "nicklist"
        managed = False


class NickModeSet(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(unique=True)
    selected_nicklist = models.ForeignKey(NickList, related_name="used_in_chats", on_delete=models.CASCADE, null=True)

    class Meta:
        db_table = "nickmodeset"
        managed = False


class NickListItem(models.Model):
    id = models.BigAutoField(primary_key=True)
    nick_list = models.ForeignKey(NickList, related_name="nick_items", on_delete=models.CASCADE)
    nick_name = models.CharField(max_length=30)

    class Meta:
        db_table = "nicklistitem"
        managed = False


class WolfOrFoxSet(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    wolf_or_fox = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "wolforfoxset"
        managed = False


class TransfersReportsChat(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    report_diamond = models.BooleanField(default=True)
    report_dollar = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "transfersreportschat"
        managed = False


class AutoStartGameTimeSetChat(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    auto_start_game_time = models.BigIntegerField(default=90)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "autostartgametimesetchat"
        managed = False


class SubscriptionConfig(models.Model):
    id = models.IntegerField(primary_key=True)
    price = models.IntegerField(default=80)
    duration_days = models.IntegerField(default=30)

    class Meta:
        db_table = "subscription_config"
        managed = False


class GroupSubscription(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "group_subscriptions"
        managed = False


class CrocodileProfile(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(User, related_name="crocodile_profile", on_delete=models.CASCADE)
    rating = models.IntegerField(default=1000)
    points = models.IntegerField(default=0)
    games_count = models.IntegerField(default=0)
    rounds_explained = models.IntegerField(default=0)
    correct_answers = models.IntegerField(default=0)
    wins = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "crocodile_profiles"
        managed = False


class CrocodileWord(models.Model):
    id = models.BigAutoField(primary_key=True)
    text = models.CharField(max_length=255, unique=True)
    language = models.CharField(max_length=8, default="uz")
    category = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    difficulty = models.CharField(max_length=16, default="medium")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "crocodile_words"
        managed = False

    def __str__(self):
        return self.text


class CrocodileChat(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(unique=True, db_index=True)
    chat_type = models.CharField(max_length=32)
    title = models.CharField(max_length=255, null=True, blank=True)
    username = models.CharField(max_length=128, null=True, blank=True)
    members_count = models.IntegerField(null=True, blank=True)
    invite_link = models.CharField(max_length=512, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "crocodile_chats"
        managed = False


class CrocodileGame(models.Model):
    id = models.BigAutoField(primary_key=True)
    chat_id = models.BigIntegerField(db_index=True)
    chat_type = models.CharField(max_length=32)
    status = models.CharField(max_length=16, default="waiting", db_index=True)
    category = models.CharField(max_length=64, null=True, blank=True)
    starter = models.ForeignKey(User, related_name="started_crocodile_games", on_delete=models.CASCADE)
    current_explainer = models.ForeignKey(User, related_name="explaining_crocodile_games", on_delete=models.CASCADE, null=True, blank=True)
    current_word = models.ForeignKey(CrocodileWord, related_name="games", on_delete=models.CASCADE, null=True, blank=True)
    round_number = models.IntegerField(default=0)
    message_id = models.IntegerField(null=True, blank=True)
    word_message_id = models.IntegerField(null=True, blank=True)
    round_started_at = models.DateTimeField(null=True, blank=True)
    claim_available_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True)
    last_correct_user = models.ForeignKey(User, related_name="last_correct_crocodile_games", on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "crocodile_games"
        managed = False


class CrocodileRound(models.Model):
    id = models.BigAutoField(primary_key=True)
    game = models.ForeignKey(CrocodileGame, related_name="rounds", on_delete=models.CASCADE)
    word = models.ForeignKey(CrocodileWord, related_name="rounds", on_delete=models.CASCADE)
    explainer = models.ForeignKey(User, related_name="explained_crocodile_rounds", on_delete=models.CASCADE)
    winner = models.ForeignKey(User, related_name="won_crocodile_rounds", on_delete=models.CASCADE, null=True, blank=True)
    round_number = models.IntegerField()
    status = models.CharField(max_length=16, default="active", db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    claim_available_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    answer_message_id = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "crocodile_rounds"
        managed = False


class CrocodileGuess(models.Model):
    id = models.BigAutoField(primary_key=True)
    round = models.ForeignKey(CrocodileRound, related_name="guesses", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="crocodile_guesses", on_delete=models.CASCADE)
    message_id = models.IntegerField()
    text = models.CharField(max_length=512)
    is_correct = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "crocodile_guesses"
        managed = False


class CrocodileScore(models.Model):
    id = models.BigAutoField(primary_key=True)
    game = models.ForeignKey(CrocodileGame, related_name="scores", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="crocodile_scores", on_delete=models.CASCADE)
    points = models.IntegerField(default=0)
    correct_answers = models.IntegerField(default=0)
    rounds_explained = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "crocodile_scores"
        managed = False
        unique_together = (("game", "user"),)


class CampaignLink(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=80)
    code = models.CharField(max_length=32, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "campaign_links"
        managed = False

    def __str__(self):
        return self.name


class CampaignVisit(models.Model):
    id = models.BigAutoField(primary_key=True)
    link = models.ForeignKey(CampaignLink, related_name="visits", on_delete=models.CASCADE)
    user = models.OneToOneField(User, related_name="campaign_visit", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "campaign_visits"
        managed = False
