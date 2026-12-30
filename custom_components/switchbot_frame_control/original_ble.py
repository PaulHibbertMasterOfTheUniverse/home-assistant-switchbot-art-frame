"""Original AI Art Frame's verified one-byte local control protocol.

Firmware 1.0 and 1.4 explicitly reject the Frame 2 bulk upload command, so image
bytes never travel over Bluetooth. Bluetooth can still ask the frame to fetch a
picture already registered in its cloud album over the frame's own Wi-Fi, which
is what Sync does in the SwitchBot app. Do not silently send a photograph through
the cloud instead.

The download commands and status layout follow se0siris/ha-switchbot-art-frame (MIT).
"""
from .local_ble import LocalFrame

class OriginalFrame(LocalFrame):
    @staticmethod
    def image_id(index):
        if isinstance(index,bool) or not isinstance(index,int) or not 1<=index<=255:
            raise ValueError('Original-frame image id must be between 1 and 255')
        return bytes([index]).hex()

    async def listed(self):
        """Raw catalogue. Its length is what the frame counts towards its ten slots."""
        info=bytes.fromhex(await self.info())
        if len(info)<7 or info[0]!=1 or info[6]>10 or len(info)<7+info[6]:
            raise RuntimeError('Invalid original-frame image catalogue')
        return list(info[7:7+info[6]])

    async def indices(self):
        # Some frames list one entry more than they hold: a zero, or the newest
        # picture a second time. Neither is another stored picture.
        return list(dict.fromkeys(i for i in await self.listed() if i))

    async def request_download(self,index):
        """Wake Wi-Fi, then fetch one registered cloud picture into the same id."""
        ix=self.image_id(index)
        await self.command('0f7a00')
        await self.command('0f7a0101'+ix)

    async def download_status(self):
        """Return (state, percent). States: 0 idle, 1 downloading, 2 finished, 3 failed."""
        status=await self.command('0f7b00')
        if len(status)<4 or status[0]!=1:raise RuntimeError('Unreadable original-frame download status')
        return status[3],status[15] if len(status)>15 else None

    async def show(self,index):
        ix=self.image_id(index)
        if index not in await self.indices():raise ValueError('Picture is not stored on this frame')
        await self.command('0f7a0300'+ix+'00000000')
        return (await self.command('0f7a02'+ix)).hex()

    async def normal(self,indices,interval=30):
        if not indices or len(indices)>10 or len(set(indices))!=len(indices):
            raise ValueError('Original frame needs a playlist of 1 to 10 unique image ids')
        if isinstance(interval,bool) or not isinstance(interval,int) or not 1<=interval<=1440:
            raise ValueError('Slideshow interval must be between 1 and 1440 minutes')
        payload=''.join(self.image_id(i) for i in indices)
        present=set(await self.indices())
        if not set(indices).issubset(present):raise ValueError('Playlist includes a picture not stored on this frame')
        await self.command('0f7a0301'+interval.to_bytes(2,'big').hex()+payload)

    async def upload_native(self,index,data,progress=None):
        raise RuntimeError('Local image upload is not established for this original-frame firmware; no cloud fallback was used')
